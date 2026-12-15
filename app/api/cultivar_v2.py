from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.auth_deps import CurrentUser
from app.api.deps_db import get_session
from app.api.openapi_ids import make_operation_id
from app.errors import NotFound, Problem
from app.repositories.cultivar import CultivarRepository

router = APIRouter(
    prefix="/api/v2/cultivars",
    tags=["v2"],
    generate_unique_id_function=make_operation_id,
)


class VegetationWindow(BaseModel):
    min: int = Field(ge=1, le=365, description="Мінімальний поріг вегетації у днях.")
    max: int = Field(ge=1, le=365, description="Максимальний вегетаційний період сорту у днях.")


class CultivarV2(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "id": 1,
                "name": "Пшениця озима Миронівська",
                "crop_type": "Пшениця",
                "vegetation_days": {"min": 30, "max": 280},
                "registration_number": "12345678",
            }
        }
    )

    id: int = Field(gt=0, description="Унікальний ідентифікатор сорту.")
    name: str = Field(min_length=2, max_length=100, description="Назва сорту рослини.")
    crop_type: str = Field(min_length=3, max_length=50, description="Культура (пшениця, кукурудза тощо).")
    vegetation_days: VegetationWindow = Field(
        description="Інтервал тривалості вегетації у форматі об'єкта з `min` та `max`."
    )
    registration_number: str = Field(
        pattern="^[A-Z0-9]{6,10}$",
        description="Реєстраційний номер сорту (6-10 латинських літер або цифр).",
    )


@router.get(
    "/{cultivar_id}",
    response_model=CultivarV2,
    summary="Отримати сорт за ID (версія v2)",
    description=(
        "Повертає картку сорту у форматі v2, де `vegetation_days` представлено об'єктом "
        "`{\"min\": 30, \"max\": <vegetation_days>}` замість скалярного числа у v1."
    ),
    responses={
        401: {"model": Problem, "description": "Невалідний або відсутній Bearer-токен."},
        404: {"model": Problem, "description": "Сорт із вказаним ID не знайдено."},
        422: {"model": Problem, "description": "Некоректний формат ідентифікатора `cultivar_id`."},
    },
)
async def get_cultivar_v2(
    cultivar_id: int,
    current_user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> CultivarV2:
    repo = CultivarRepository(session)
    cultivar = await repo.get_by_id(cultivar_id)
    if not cultivar:
        raise NotFound(detail="Сорт не знайдено")
    return CultivarV2(
        id=cultivar.id,
        name=cultivar.name,
        crop_type=cultivar.crop_type,
        vegetation_days=VegetationWindow(min=30, max=cultivar.vegetation_days),
        registration_number=cultivar.registration_number,
    )