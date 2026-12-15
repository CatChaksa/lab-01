from datetime import datetime, timedelta, timezone
from typing import Annotated
import uuid

from fastapi import APIRouter, Depends, status
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.auth_deps import CurrentUser
from app.api.deps_db import get_session
from app.api.openapi_ids import make_operation_id
from app.core.security import (
    DUMMY_HASH,
    create_access_token,
    create_refresh_token,
    get_password_hash,
    get_token_hash,
    verify_password,
)
from app.errors import DuplicateRegistration, Problem, Unauthorized
from app.models.refresh_token import RefreshToken
from app.models.user import User
from app.schemas.user import UserCreate, UserPublic

router = APIRouter(
    prefix="/auth",
    tags=["Автентифікація"],
    generate_unique_id_function=make_operation_id,
)


class RefreshRequest(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.sample.refresh_token"
            }
        }
    )

    refresh_token: str = Field(
        min_length=10,
        description="Активний refresh-токен, отриманий під час входу або попереднього оновлення.",
    )


class TokenResponse(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.sample.access_token",
                "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.sample.refresh_token",
                "token_type": "bearer",
                "expires_in": 900,
            }
        }
    )

    access_token: str = Field(description="JWT access-токен для заголовка Authorization: Bearer.")
    refresh_token: str = Field(description="Одноразовий refresh-токен із ротацією.")
    token_type: str = Field(default="bearer", description="Тип токена авторизації.")
    expires_in: int = Field(description="Час життя access-токена в секундах.")


AUTH_ERROR_RESPONSES: dict[int | str, dict] = {
    401: {
        "model": Problem,
        "description": "Невірні облікові дані або недійсний / відкликаний / прострочений токен.",
    },
    409: {
        "model": Problem,
        "description": "Користувач із такою електронною поштою вже зареєстрований.",
    },
    422: {
        "model": Problem,
        "description": "Помилка валідації вхідних даних.",
    },
}


@router.post(
    "/register",
    response_model=UserPublic,
    status_code=status.HTTP_201_CREATED,
    summary="Реєстрація нового користувача",
    description=(
        "Створює обліковий запис користувача з роллю `user` та повертає `201 Created`. "
        "Якщо `email` уже зайнятий — повертає `409 Conflict`."
    ),
    responses={
        409: AUTH_ERROR_RESPONSES[409],
        422: AUTH_ERROR_RESPONSES[422],
    },
)
async def register(
    data: UserCreate,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> UserPublic:
    existing = await session.scalar(select(User).where(User.email == data.email))
    if existing:
        raise DuplicateRegistration(detail="Користувач із такою поштою вже існує")

    user = User(
        email=data.email,
        pw_hash=get_password_hash(data.password),
        role="user",
    )
    session.add(user)
    await session.flush()
    await session.commit()

    return UserPublic.model_validate(user)


@router.post(
    "/token",
    response_model=TokenResponse,
    summary="Вхід і отримання пари токенів",
    description=(
        "Приймає форму `application/x-www-form-urlencoded` (`username` = email, `password`). "
        "Повертає `access_token` (TTL 900 с) та `refresh_token` (TTL 30 діб). "
        "При невірній пошті чи паролі повертає `401` із константною затримкою."
    ),
    responses={
        401: AUTH_ERROR_RESPONSES[401],
        422: AUTH_ERROR_RESPONSES[422],
    },
)
async def login(
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> TokenResponse:
    user = await session.scalar(select(User).where(User.email == form_data.username))

    if not user:
        verify_password(form_data.password, DUMMY_HASH)
        raise Unauthorized(detail="Невірна пошта або пароль")

    if not verify_password(form_data.password, user.pw_hash):
        raise Unauthorized(detail="Невірна пошта або пароль")

    access_token = create_access_token(subject=user.id)
    refresh_token = create_refresh_token(subject=user.id)

    token_record = RefreshToken(
        token_hash=get_token_hash(refresh_token),
        family_id=uuid.uuid4(),
        user_id=user.id,
        expires_at=datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(days=30),
    )
    session.add(token_record)

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer",
        expires_in=900,
    )


@router.get(
    "/me",
    response_model=UserPublic,
    summary="Профіль поточного користувача",
    description="Повертає дані поточного автентифікованого користувача за Bearer access-токеном.",
    responses={
        401: AUTH_ERROR_RESPONSES[401],
    },
)
async def read_users_me(current_user: CurrentUser) -> UserPublic:
    return UserPublic.model_validate(current_user)


@router.post(
    "/refresh",
    response_model=TokenResponse,
    summary="Оновити access та refresh токени",
    description=(
        "Виконує ротацію `refresh_token`: позначає використаний токен як відкликаний "
        "і повертає нову пару токенів у тій самій `family_id`. "
        "Повторне використання або прострочений/відкликаний токен повертає `401`."
    ),
    responses={
        401: AUTH_ERROR_RESPONSES[401],
        422: AUTH_ERROR_RESPONSES[422],
    },
)
async def refresh_tokens(
    data: RefreshRequest,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> TokenResponse:
    token_hash = get_token_hash(data.refresh_token)
    token_record = await session.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == token_hash)
    )
    if not token_record:
        raise Unauthorized(detail="Недійсний або прострочений refresh-токен")

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    if token_record.expires_at <= now:
        raise Unauthorized(detail="Недійсний або прострочений refresh-токен")

    if token_record.revoked or token_record.used_at is not None:
        raise Unauthorized(detail="Недійсний або прострочений refresh-токен")

    token_record.used_at = now
    token_record.revoked = True

    new_access_token = create_access_token(subject=token_record.user_id)
    new_refresh_token = create_refresh_token(subject=token_record.user_id)

    new_record = RefreshToken(
        token_hash=get_token_hash(new_refresh_token),
        family_id=token_record.family_id,
        user_id=token_record.user_id,
        expires_at=now + timedelta(days=30),
    )
    session.add(new_record)
    await session.commit()

    return TokenResponse(
        access_token=new_access_token,
        refresh_token=new_refresh_token,
        token_type="bearer",
        expires_in=900,
    )


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Вихід і відкликання сімейства refresh-токенів",
    description=(
        "Відкликає всі refresh-токени в сімействі (`family_id`), до якого належить переданий токен, "
        "та повертає `204 No Content`."
    ),
    responses={
        422: AUTH_ERROR_RESPONSES[422],
    },
)
async def logout(
    data: RefreshRequest,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> None:
    token_hash = get_token_hash(data.refresh_token)
    token_record = await session.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == token_hash)
    )
    if token_record:
        family_tokens = await session.scalars(
            select(RefreshToken).where(RefreshToken.family_id == token_record.family_id)
        )
        for item in family_tokens:
            item.revoked = True
        await session.commit()
    return None