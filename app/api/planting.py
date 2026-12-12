from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import CurrentUser, get_current_user, Pagination
from app.schemas.planting import PlantingCreate, PlantingPublic, PlantingUpdate
from app.repos.memory import plantings_db

router = APIRouter(
    prefix="/plantings",
    tags=["Висадки партій"],
    dependencies=[Depends(get_current_user)]
)


class PlantingRepo:
    def get_all(self, limit: int, offset: int):
        items = list(plantings_db.values())
        return items[offset:offset + limit]

    def get_by_id(self, planting_id: int):
        return plantings_db.get(planting_id)

    def create(self, data: dict):
        new_id = len(plantings_db) + 1
        new_item = {"id": new_id, **data}
        plantings_db[new_id] = new_item
        return new_item

    def update(self, planting_id: int, data: dict):
        if planting_id not in plantings_db:
            return None
        plantings_db[planting_id].update(data)
        return plantings_db[planting_id]

    def delete(self, planting_id: int) -> bool:
        if planting_id in plantings_db:
            del plantings_db[planting_id]
            return True
        return False


@router.get("", response_model=list[PlantingPublic])
async def list_plantings(pagination: Pagination) -> list[dict]:
    repo = PlantingRepo()
    return repo.get_all(**pagination)


@router.get("/{planting_id}", response_model=PlantingPublic)
async def get_planting(planting_id: int) -> dict:
    repo = PlantingRepo()
    planting = repo.get_by_id(planting_id)
    if not planting:
        raise HTTPException(status_code=404, detail="Висадку не знайдено")
    return planting


@router.post("", response_model=PlantingPublic, status_code=status.HTTP_201_CREATED)
async def create_planting(data: PlantingCreate) -> dict:
    repo = PlantingRepo()
    return repo.create(data.model_dump())


@router.patch("/{planting_id}", response_model=PlantingPublic)
async def update_planting(planting_id: int, data: PlantingUpdate) -> dict:
    repo = PlantingRepo()
    
    existing = repo.get_by_id(planting_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Висадку не знайдено")

    if existing.get("status") in ("completed", "cancelled"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Неможливо змінити вже завершену або скасовану висадку"
        )

    fields = data.model_dump(exclude_unset=True)
    if not fields:
        raise HTTPException(status_code=400, detail="Порожнє тіло запиту")
        
    updated = repo.update(planting_id, fields)
    return updated


@router.delete("/{planting_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_planting(planting_id: int) -> None:
    repo = PlantingRepo()
    repo.delete(planting_id)
    return None