from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Body, Depends, Path, Query, Response, status
import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.auth_deps import CurrentUser, require_roles
from app.api.deps_db import get_session
from app.api.openapi_ids import make_operation_id
from app.core.cache import cultivars_cache
from app.errors import (
    DependencyUnavailable,
    DuplicateRegistration,
    Gone,
    NotFound,
    Problem,
    ValidationError,
)
from app.models.user import User
from app.repositories.cultivar import CultivarRepository
from app.schemas.cultivar import CultivarCreate, CultivarPublic, CultivarUpdate
from app.schemas.filters import CultivarQueryParams
from app.services.external_check import ExternalCheck, get_external_check

router = APIRouter(
    prefix="/cultivars",
    tags=["cultivars"],
    deprecated=True,
    generate_unique_id_function=make_operation_id,
)

SUNSET = datetime(2026, 12, 31, 23, 59, 59, tzinfo=timezone.utc)

CULTIVAR_ERROR_RESPONSES: dict[int | str, dict] = {
    401: {"model": Problem, "description": "Невалідний або відсутній Bearer-токен."},
    403: {"model": Problem, "description": "Недостатньо прав (потрібна роль `admin`)."},
    404: {"model": Problem, "description": "Сорт із вказаним ID не знайдено."},
    409: {
        "model": Problem,
        "description": "Конфлікт: сорт із таким `registration_number` уже існує.",
    },
    410: {
        "model": Problem,
        "description": "Версію v1 вимкнено після дати sunset (`2026-12-31T23:59:59Z`).",
    },
    422: {
        "model": Problem,
        "description": "Помилка валідації параметрів або порожнє тіло запиту.",
    },
}


@router.get(
    "",
    response_model=list[CultivarPublic],
    summary="Список сортів із фільтрацією та сортуванням",
    description=(
        "Повертає список сортів рослин (маршрут v1 позначено як `deprecated`; "
        "за замовчуванням сортується за `name`). Підтримує фільтрацію за `crop_type`, "
        "межами `min_vegetation_days` / `max_vegetation_days` та пагінацію через `limit` і `offset`."
    ),
    responses={
        401: CULTIVAR_ERROR_RESPONSES[401],
        422: CULTIVAR_ERROR_RESPONSES[422],
    },
)
async def list_cultivars(
    session: Annotated[AsyncSession, Depends(get_session)],
    current_user: CurrentUser,
    filters: Annotated[CultivarQueryParams, Query()],
) -> list[CultivarPublic]:
    cache_key = (
        f"cultivars:list:"
        f"crop={filters.crop_type}:"
        f"min_veg={filters.min_vegetation_days}:"
        f"max_veg={filters.max_vegetation_days}:"
        f"sort={filters.sort}:"
        f"limit={filters.limit}:"
        f"offset={filters.offset}"
    )
    hit, cached_items = cultivars_cache.get(cache_key)
    if hit:
        return cached_items

    repo = CultivarRepository(session)
    items = await repo.get_all(limit=1000, offset=0)

    if filters.crop_type:
        items = [i for i in items if i.crop_type == filters.crop_type]
    if filters.min_vegetation_days:
        items = [i for i in items if i.vegetation_days >= filters.min_vegetation_days]
    if filters.max_vegetation_days:
        items = [i for i in items if i.vegetation_days <= filters.max_vegetation_days]

    reverse = filters.sort.startswith("-")
    sort_key = filters.sort.lstrip("-")
    items.sort(key=lambda x: getattr(x, sort_key, ""), reverse=reverse)

    start = filters.offset
    end = start + filters.limit
    items = items[start:end]

    result = [CultivarPublic.model_validate(i) for i in items]
    cultivars_cache.set(cache_key, result, ttl=30.0)
    return result


@router.get(
    "/{cultivar_id}",
    response_model=CultivarPublic,
    summary="Отримати сорт за ID",
    description=(
        "Повертає картку сорту за `cultivar_id` разом із заголовками `Deprecation` і `Sunset`. "
        "Після настання `SUNSET` повертає `410 Gone` із посиланням на `/api/v2/cultivars`."
    ),
    responses={
        401: CULTIVAR_ERROR_RESPONSES[401],
        404: CULTIVAR_ERROR_RESPONSES[404],
        410: CULTIVAR_ERROR_RESPONSES[410],
        422: CULTIVAR_ERROR_RESPONSES[422],
    },
)
async def get_cultivar(
    cultivar_id: Annotated[
        int,
        Path(
            ge=1,
            openapi_examples={
                "existing": {"summary": "Існуючий сорт", "value": 1},
                "not_found": {"summary": "Неіснуючий ID (404)", "value": 999999},
            },
        ),
    ],
    current_user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_session)],
    response: Response,
) -> CultivarPublic:
    if datetime.now(timezone.utc) > SUNSET:
        raise Gone(
            detail="Версію v1 вимкнено",
            successor="/api/v2/cultivars",
        )

    response.headers["Deprecation"] = "true"
    response.headers["Sunset"] = "Wed, 31 Dec 2026 23:59:59 GMT"
    repo = CultivarRepository(session)
    cultivar = await repo.get_by_id(cultivar_id)
    if not cultivar:
        raise NotFound(detail="Сорт не знайдено")
    return CultivarPublic.model_validate(cultivar)


@router.post(
    "",
    response_model=CultivarPublic,
    status_code=status.HTTP_201_CREATED,
    summary="Створити сорт рослини",
    description=(
        "Додає новий сорт до каталогу та повертає заголовок `Location` із адресою створеного ресурсу. "
        "Якщо `registration_number` уже зайнятий — повертає `409`."
    ),
    responses={
        401: CULTIVAR_ERROR_RESPONSES[401],
        409: CULTIVAR_ERROR_RESPONSES[409],
        422: CULTIVAR_ERROR_RESPONSES[422],
    },
)
async def create_cultivar(
    data: Annotated[
        CultivarCreate,
        Body(
            openapi_examples={
                "wheat": {
                    "summary": "Зернова культура",
                    "value": {
                        "name": "Миронівська 808",
                        "registration_number": "ACC1001",
                        "crop_type": "wheat",
                        "vegetation_days": 280,
                    },
                },
                "sunflower": {
                    "summary": "Олійна культура",
                    "value": {
                        "name": "Збруч",
                        "registration_number": "ACC1002",
                        "crop_type": "sunflower",
                        "vegetation_days": 105,
                    },
                },
            }
        ),
    ],
    response: Response,
    current_user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_session)],
    ext: Annotated[ExternalCheck, Depends(get_external_check)] = None,
) -> CultivarPublic:
    repo = CultivarRepository(session)

    if ext is not None:
        try:
            valid = await ext.check_code(data.registration_number)
        except httpx.ReadTimeout:
            raise DependencyUnavailable(
                detail="Зовнішній сервіс перевірки кодів недоступний",
                retry_after=30,
            )
        if not valid:
            raise ValidationError(
                detail="Реєстраційний номер не пройшов зовнішню перевірку"
            )

    existing = await repo.get_all(limit=1000, offset=0)
    if any(c.registration_number == data.registration_number for c in existing):
        raise DuplicateRegistration(detail="Сорт із таким реєстраційним номером вже існує")

    new_cultivar = await repo.create(data.model_dump())
    cultivars_cache.invalidate_prefix("cultivars:")
    response.headers["Location"] = f"/api/v1/cultivars/{new_cultivar.id}"
    return CultivarPublic.model_validate(new_cultivar)


@router.patch(
    "/{cultivar_id}",
    response_model=CultivarPublic,
    summary="Оновити дані сорту",
    description=(
        "Частково оновлює поля сорту за `cultivar_id`. "
        "Порожнє тіло запиту відхиляється з `422`, а відсутній запис — з `404`."
    ),
    responses={
        401: CULTIVAR_ERROR_RESPONSES[401],
        404: CULTIVAR_ERROR_RESPONSES[404],
        422: CULTIVAR_ERROR_RESPONSES[422],
    },
)
async def update_cultivar(
    cultivar_id: int,
    data: CultivarUpdate,
    current_user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> CultivarPublic:
    repo = CultivarRepository(session)
    fields = data.model_dump(exclude_unset=True)

    if not fields:
        raise ValidationError(detail="Порожнє тіло запиту")

    updated = await repo.update(cultivar_id, fields)
    if not updated:
        raise NotFound(detail="Сорт не знайдено")

    cultivars_cache.invalidate_prefix("cultivars:")
    return CultivarPublic.model_validate(updated)


@router.delete(
    "/{cultivar_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Видалити сорт",
    description=(
        "Видаляє сорт за `cultivar_id` і повертає `204 No Content`. "
        "Доступно лише користувачам із роллю `admin` (`403` для інших ролей)."
    ),
    responses={
        401: CULTIVAR_ERROR_RESPONSES[401],
        403: CULTIVAR_ERROR_RESPONSES[403],
        422: CULTIVAR_ERROR_RESPONSES[422],
    },
)
async def delete_cultivar(
    cultivar_id: int,
    current_user: Annotated[User, Depends(require_roles("admin"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> None:
    repo = CultivarRepository(session)
    await repo.delete(cultivar_id)
    cultivars_cache.invalidate_prefix("cultivars:")
    return None