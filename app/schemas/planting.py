from datetime import date
from pydantic import BaseModel, Field, ConfigDict, model_validator


class PlantingBase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cultivar_id: int = Field(gt=0, description="ID сорту рослини")
    agronomist_name: str = Field(
        min_length=3, max_length=100,
        examples=["Іваненко Іван Іванович"],
        description="ПІБ агронома"
    )
    planting_date: date = Field(description="Дата висадки")
    area_hectares: float = Field(
        gt=0, le=10000,
        examples=[15.5],
        description="Площа висадки в гектарах"
    )
    seed_amount_kg: float = Field(
        gt=0, le=50000,
        examples=[250.0],
        description="Кількість насіння в кілограмах"
    )
    status: str = Field(
        default="active", 
        pattern=r"^(active|completed|cancelled)$",
        description="Статус висадки: active, completed або cancelled"
    )


class PlantingCreate(PlantingBase):
    pass


class PlantingUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cultivar_id: int | None = Field(None, gt=0)
    agronomist_name: str | None = Field(None, min_length=3, max_length=100)
    planting_date: date | None = None
    area_hectares: float | None = Field(None, gt=0, le=10000)
    seed_amount_kg: float | None = Field(None, gt=0, le=50000)

    status: str | None = Field(None, pattern=r"^(active|completed|cancelled)$")

class PlantingPublic(PlantingBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: date | None = None