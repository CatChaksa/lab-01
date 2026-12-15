from datetime import date
from pydantic import BaseModel, Field, ConfigDict, field_validator


class CultivarBase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(
        min_length=2, max_length=100,
        examples=["Пшениця озима Миронівська"],
        description="Назва сорту рослини"
    )
    crop_type: str = Field(
        min_length=3, max_length=50,
        examples=["Пшениця"],
        description="Культура (пшениця, кукурудза, соняшник тощо)"
    )
    vegetation_days: int = Field(
        ge=30, le=365,
        examples=[280],
        description="Вегетаційний період у днях"
    )
    registration_number: str = Field(
        pattern=r"^[A-Z0-9]{6,10}$",
        examples=["12345678"],
        description="Реєстраційний номер сорту (6-10 цифр)"
    )

    @field_validator("name", "crop_type")
    @classmethod
    def normalize_string(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Поле не може складатися лише з пробілів")
        return v


class CultivarCreate(CultivarBase):
    pass 


class CultivarUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(None, min_length=2, max_length=100)
    crop_type: str | None = Field(None, min_length=3, max_length=50)
    vegetation_days: int | None = Field(None, ge=30, le=365)
    registration_number: str | None = Field(None, pattern=r"^\d{6,10}$")


class CultivarPublic(CultivarBase):
    model_config = ConfigDict(from_attributes=True, extra="forbid")
    id: int
    description: str | None = None