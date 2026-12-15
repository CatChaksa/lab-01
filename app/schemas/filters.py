from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class CultivarQueryParams(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "crop_type": "Пшениця",
                    "min_vegetation_days": 90,
                    "max_vegetation_days": 300,
                    "sort": "name",
                    "limit": 20,
                    "offset": 0,
                }
            ]
        }
    )

    crop_type: str | None = Field(
        default=None,
        min_length=3,
        max_length=50,
        description="Фільтр за типом культури",
    )
    min_vegetation_days: int | None = Field(
        default=None,
        ge=30,
        le=365,
        description="Мінімальна тривалість вегетації у днях",
    )
    max_vegetation_days: int | None = Field(
        default=None,
        ge=30,
        le=365,
        description="Максимальна тривалість вегетації у днях",
    )
    sort: Literal["name", "-name", "vegetation_days", "-vegetation_days"] = Field(
        default="name",
        description="Поле сортування (`name`, `-name`, `vegetation_days`, `-vegetation_days`)",
    )
    limit: int = Field(
        default=20,
        ge=1,
        le=100,
        description="Кількість записів на сторінці (1..100)",
    )
    offset: int = Field(
        default=0,
        ge=0,
        description="Зміщення від початку вибірки (>= 0)",
    )