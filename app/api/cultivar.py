from typing import Annotated
from fastapi import APIRouter, HTTPException, Response, status, Query

from app.api.deps import RepoDep, CurrentUser
from app.schemas.cultivar import CultivarCreate, CultivarPublic, CultivarUpdate
from app.schemas.filters import CultivarQueryParams

router = APIRouter(prefix="/cultivars", tags=["Сорти рослин"])


@router.get("", response_model=list[CultivarPublic])
async def list_cultivars(
    repo: RepoDep,
    filters: Annotated[CultivarQueryParams, Query()] 
) -> list[dict]:
    items = repo.get_all(limit=1000, offset=0)

    if filters.crop_type:
        items = [i for i in items if i.get("crop_type") == filters.crop_type]
    if filters.min_vegetation_days:
        items = [i for i in items if i.get("vegetation_days", 0) >= filters.min_vegetation_days]
    if filters.max_vegetation_days:
        items = [i for i in items if i.get("vegetation_days", 0) <= filters.max_vegetation_days]

    reverse = filters.sort.startswith("-")
    sort_key = filters.sort.lstrip("-")
    items.sort(key=lambda x: x.get(sort_key, ""), reverse=reverse)

    start = filters.offset
    end = start + filters.limit
    return items[start:end]


@router.get("/{cultivar_id}", response_model=CultivarPublic)
async def get_cultivar(cultivar_id: int, repo: RepoDep) -> dict:
    cultivar = repo.get_by_id(cultivar_id)
    if not cultivar:
        raise HTTPException(status_code=404, detail="Сорт не знайдено")
    return cultivar


@router.post("", response_model=CultivarPublic, status_code=status.HTTP_201_CREATED)
async def create_cultivar(
    data: CultivarCreate,
    repo: RepoDep,
    user: CurrentUser,
    response: Response
) -> dict:
    existing = [c for c in repo.get_all(1000, 0) if c["registration_number"] == data.registration_number]
    if existing:
        raise HTTPException(status_code=409, detail="Сорт із таким реєстраційним номером вже існує")

    new_cultivar = repo.create(data.model_dump())
    response.headers["Location"] = f"/api/v1/cultivars/{new_cultivar['id']}"
    return new_cultivar


@router.patch("/{cultivar_id}", response_model=CultivarPublic)
async def update_cultivar(
    cultivar_id: int,
    data: CultivarUpdate,
    repo: RepoDep,
    user: CurrentUser
) -> dict:
    fields = data.model_dump(exclude_unset=True)
    if not fields:
        raise HTTPException(status_code=400, detail="Порожнє тіло запиту")
    updated = repo.update(cultivar_id, fields)
    if not updated:
        raise HTTPException(status_code=404, detail="Сорт не знайдено")
    return updated


@router.delete("/{cultivar_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_cultivar(cultivar_id: int, repo: RepoDep, user: CurrentUser) -> None:
    repo.delete(cultivar_id)
    return None