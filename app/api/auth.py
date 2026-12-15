from datetime import datetime, timezone
from typing import Annotated
import uuid

from fastapi import APIRouter, Depends, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps_db import get_session
from app.api.auth_deps import CurrentUser
from app.core.security import (
    create_access_token, create_refresh_token, 
    get_password_hash, verify_password, DUMMY_HASH, get_token_hash
)
from app.models.user import User
from app.models.refresh_token import RefreshToken
from app.schemas.user import UserCreate, UserPublic
from app.api.openapi_ids import make_operation_id

from app.errors import (
    DuplicateRegistration,
    Unauthorized,
    NotFound,
    AppError,
)

router = APIRouter(prefix="/auth", tags=["Автентифікація"], generate_unique_id_function=make_operation_id,)


@router.post("/register", response_model=UserPublic, status_code=status.HTTP_201_CREATED)
async def register(
    data: UserCreate,
    session: Annotated[AsyncSession, Depends(get_session)]
) -> UserPublic:

    existing = await session.scalar(select(User).where(User.email == data.email))
    if existing:
        raise DuplicateRegistration(detail="Користувач із такою поштою вже існує")
    
    user = User(
        email=data.email,
        pw_hash=get_password_hash(data.password),
        role="user"
    )
    session.add(user)
    await session.flush()
    await session.commit()
    
    return UserPublic.model_validate(user)


@router.post("/token")
async def login(
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
    session: Annotated[AsyncSession, Depends(get_session)]
):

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
        expires_at=datetime.now(timezone.utc).replace(tzinfo=None) + 
                   __import__('datetime').timedelta(days=30)
    )
    session.add(token_record)
    
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "expires_in": 900 
    }


@router.get("/me", response_model=UserPublic)
async def read_users_me(current_user: CurrentUser) -> UserPublic:
    return UserPublic.model_validate(current_user)

from pydantic import BaseModel


class RefreshRequest(BaseModel):
    refresh_token: str


@router.post("/refresh")
async def refresh_tokens(
    data: RefreshRequest,
    session: Annotated[AsyncSession, Depends(get_session)],
):
    credentials_exception = Unauthorized(detail="Недійсний або прострочений refresh-токен")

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
        expires_at=now + __import__("datetime").timedelta(days=30),
    )
    session.add(new_record)
    await session.commit()

    return {
        "access_token": new_access_token,
        "refresh_token": new_refresh_token,
        "token_type": "bearer",
        "expires_in": 900,
    }


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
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