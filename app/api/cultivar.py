from fastapi import APIRouter, HTTPException, Response, status

from app.api.deps import RepoDep, CurrentUser, Pagination
from app.schemas.cultivar import CultivarCreate, CultivarPublic, CultivarUpdate


router = APIRouter(prefix="/cultivars", tags=["Сорти рослин"])


@router.get("", response_model=list[CultivarPublic])
async def list_cultivars(repo: RepoDep, pagination: Pagination) -> list[dict]:
    return repo.get_all(**pagination)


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
    if not repo.delete(cultivar_id):
        raise HTTPException(status_code=404, detail="Сорт не знайдено")
    return None