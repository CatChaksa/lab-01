from datetime import date, datetime
from typing import Any
from pydantic import BaseModel, ConfigDict, Field


class PlantingBase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cultivar_id: int = Field(gt=0, description="ID сорту рослини")
    agronomist_name: str = Field(
        min_length=3,
        max_length=100,
        examples=["Іваненко Іван Іванович"],
        description="ПІБ агронома",
    )
    planting_date: date = Field(description="Дата висадки")
    area_hectares: float = Field(
        gt=0,
        le=10000,
        examples=[15.5],
        description="Площа висадки в гектарах",
    )
    seed_amount_kg: float = Field(
        gt=0,
        le=50000,
        examples=[250.0],
        description="Кількість насіння в кілограмах",
    )
    status: str = Field(
        default="active",
        pattern=r"^(active|completed|cancelled)$",
        description="Статус висадки: active, completed або cancelled",
    )


class PlantingCreate(PlantingBase):
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "examples": [
                {
                    "cultivar_id": 1,
                    "agronomist_name": "Іваненко Іван Іванович",
                    "planting_date": "2026-05-10",
                    "area_hectares": 15.5,
                    "seed_amount_kg": 250.0,
                    "status": "active",
                }
            ]
        },
    )


class PlantingUpdate(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "examples": [
                {
                    "area_hectares": 20.0,
                    "seed_amount_kg": 310.0,
                }
            ]
        },
    )

    cultivar_id: int | None = Field(default=None, gt=0, description="Новий ID сорту рослини")
    agronomist_name: str | None = Field(
        default=None,
        min_length=3,
        max_length=100,
        description="Оновлений ПІБ агронома",
    )
    planting_date: date | None = Field(default=None, description="Оновлена дата висадки")
    area_hectares: float | None = Field(
        default=None,
        gt=0,
        le=10000,
        description="Оновлена площа висадки в гектарах",
    )
    seed_amount_kg: float | None = Field(
        default=None,
        gt=0,
        le=50000,
        description="Оновлена кількість насіння в кілограмах",
    )
    status: str | None = Field(
        default=None,
        pattern=r"^(active|completed|cancelled)$",
        description="Новий статус висадки: active, completed або cancelled",
    )


class PlantingPublic(PlantingBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime | None = None


class PlantingCursorPage(BaseModel):
    items: list[PlantingPublic]
    next_cursor: str | None = Field(
        default=None,
        description="Base64-курсор за ключем (planting_date, id) для наступної сторінки",
    )
    has_more: bool = Field(
        description="Чи є ще записи після поточного курсора"
    )

class PlantingJobResponse(BaseModel):
    job_id: str
    job_type: str
    status: str
    created_at: datetime
    started_at: datetime | None = None
    finished_at: datetime | None = None
    result: dict[str, Any] | None = None
    error: str | None = None