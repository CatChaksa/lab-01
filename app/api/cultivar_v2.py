from typing import Annotated
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel

from app.api.deps_db import get_session
from app.api.auth_deps import CurrentUser
from app.repositories.cultivar import CultivarRepository
from app.errors import NotFound
from app.api.openapi_ids import make_operation_id

router = APIRouter(prefix="/api/v2/cultivars", tags=["v2"], generate_unique_id_function=make_operation_id,)


class CultivarV2(BaseModel):
    id: int
    name: str
    crop_type: str
    vegetation_days: dict
    registration_number: str


@router.get("/{cultivar_id}", response_model=CultivarV2)
async def get_cultivar_v2(
    cultivar_id: int,
    current_user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_session)],  # <--- ОСЬ ТАК
):
    repo = CultivarRepository(session)
    cultivar = await repo.get_by_id(cultivar_id)
    if not cultivar:
        raise NotFound(detail="Сорт не знайдено")
    return CultivarV2(
        id=cultivar.id,
        name=cultivar.name,
        crop_type=cultivar.crop_type,
        vegetation_days={"min": 30, "max": cultivar.vegetation_days},
        registration_number=cultivar.registration_number,
    )