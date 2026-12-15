from typing import Annotated
from fastapi import APIRouter, Response, status, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps_db import get_session
from app.repositories.cultivar import CultivarRepository
from app.schemas.cultivar import CultivarCreate, CultivarPublic, CultivarUpdate
from app.schemas.filters import CultivarQueryParams
from app.api.auth_deps import CurrentUser, require_roles
from app.models.user import User
from app.errors import NotFound, DuplicateRegistration, ValidationError, Gone
from datetime import datetime, timezone
from app.api.openapi_ids import make_operation_id

router = APIRouter(prefix="/cultivars", tags=["Сорти рослин"], deprecated=True, generate_unique_id_function=make_operation_id,)

SUNSET = datetime(2026, 12, 31, 23, 59, 59, tzinfo=timezone.utc)

@router.get("", response_model=list[CultivarPublic])
async def list_cultivars(
    session: Annotated[AsyncSession, Depends(get_session)],
    current_user: CurrentUser,
    filters: Annotated[CultivarQueryParams, Query()] = None
) -> list[CultivarPublic]:
    repo = CultivarRepository(session)

    items = await repo.get_all(limit=1000, offset=0)
    
    if filters:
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
    
    return [CultivarPublic.model_validate(i) for i in items]


@router.get("/{cultivar_id}", response_model=CultivarPublic)
async def get_cultivar(
    cultivar_id: int,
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


@router.post("", response_model=CultivarPublic, status_code=status.HTTP_201_CREATED)
async def create_cultivar(
    data: CultivarCreate,
    response: Response,
    current_user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_session)]
) -> CultivarPublic:
    repo = CultivarRepository(session)
    
    existing = await repo.get_all(limit=1000, offset=0)
    if any(c.registration_number == data.registration_number for c in existing):
        raise DuplicateRegistration(detail="Сорт із таким реєстраційним номером вже існує")

    new_cultivar = await repo.create(data.model_dump())
    response.headers["Location"] = f"/api/v1/cultivars/{new_cultivar.id}"
    return CultivarPublic.model_validate(new_cultivar)


@router.patch("/{cultivar_id}", response_model=CultivarPublic)
async def update_cultivar(
    cultivar_id: int,
    data: CultivarUpdate,
    current_user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_session)]
) -> CultivarPublic:
    repo = CultivarRepository(session)
    fields = data.model_dump(exclude_unset=True)
    
    if not fields:
        raise ValidationError(detail="Порожнє тіло запиту")

    updated = await repo.update(cultivar_id, fields)
    if not updated:
        raise NotFound(detail="Сорт не знайдено")
    
    return CultivarPublic.model_validate(updated)


@router.delete("/{cultivar_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_cultivar(
    cultivar_id: int,
    current_user: Annotated[User, Depends(require_roles("admin"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> None:
    repo = CultivarRepository(session)
    await repo.delete(cultivar_id)
    return None