from typing import Annotated
from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps_db import get_session
from app.api.auth_deps import CurrentUser, get_current_user
from app.repositories.planting import PlantingRepository
from app.schemas.planting import PlantingCreate, PlantingPublic, PlantingUpdate
from app.errors import NotFound, PlantingClosed, ValidationError
from app.api.openapi_ids import make_operation_id

router = APIRouter(
    prefix="/plantings",
    tags=["Висадки партій"],
    dependencies=[Depends(get_current_user)],
    generate_unique_id_function=make_operation_id,
)


@router.get("", response_model=list[PlantingPublic])
async def list_plantings(
    session: Annotated[AsyncSession, Depends(get_session)],
    current_user: CurrentUser,
    limit: int = 20,
    offset: int = 0,
) -> list[PlantingPublic]:
    repo = PlantingRepository(session)
    items = await repo.get_all(current_user.id, limit, offset)
    return [PlantingPublic.model_validate(i) for i in items]


@router.get("/{planting_id}", response_model=PlantingPublic)
async def get_planting(
    planting_id: int,
    current_user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> PlantingPublic:
    repo = PlantingRepository(session)
    planting = await repo.get_by_id(planting_id, current_user.id)
    if not planting:
        raise NotFound(detail="Висадку не знайдено")
    return PlantingPublic.model_validate(planting)


@router.post("", response_model=PlantingPublic, status_code=status.HTTP_201_CREATED)
async def create_planting(
    data: PlantingCreate,
    current_user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> PlantingPublic:
    repo = PlantingRepository(session)
    new_planting = await repo.create(data.model_dump(), owner_id=current_user.id)
    return PlantingPublic.model_validate(new_planting)


@router.patch("/{planting_id}", response_model=PlantingPublic)
async def update_planting(
    planting_id: int,
    data: PlantingUpdate,
    current_user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> PlantingPublic:
    repo = PlantingRepository(session)

    existing = await repo.get_by_id(planting_id, current_user.id)
    if not existing:
        raise NotFound(detail="Висадку не знайдено")
    if existing.status in ("completed", "cancelled"):
        raise PlantingClosed(detail="Неможливо змінити завершену або скасовану висадку")

    fields = data.model_dump(exclude_unset=True)
    if not fields:
        raise ValidationError(detail="Порожнє тіло запиту")

    updated = await repo.update(planting_id, current_user.id, fields)
    return PlantingPublic.model_validate(updated)


@router.delete("/{planting_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_planting(
    planting_id: int,
    current_user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> None:
    repo = PlantingRepository(session)
    deleted = await repo.delete(planting_id, current_user.id)
    if not deleted:
        raise NotFound(detail="Висадку не знайдено")
    return None