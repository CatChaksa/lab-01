from pydantic import BaseModel, ConfigDict, Field, field_validator


class CultivarBase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(
        min_length=2,
        max_length=100,
        examples=["Пшениця озима Миронівська"],
        description="Назва сорту рослини",
    )
    crop_type: str = Field(
        min_length=3,
        max_length=50,
        examples=["Пшениця"],
        description="Культура (пшениця, кукурудза, соняшник тощо)",
    )
    vegetation_days: int = Field(
        ge=30,
        le=365,
        examples=[280],
        description="Вегетаційний період у днях",
    )
    registration_number: str = Field(
        pattern=r"^[A-Z0-9]{6,10}$",
        examples=["12345678"],
        description="Реєстраційний номер сорту (6-10 літер або цифр)",
    )

    @field_validator("name", "crop_type")
    @classmethod
    def normalize_string(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Поле не може складатися лише з пробілів")
        return v


class CultivarCreate(CultivarBase):
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "examples": [
                {
                    "name": "Пшениця озима Миронівська",
                    "crop_type": "Пшениця",
                    "vegetation_days": 280,
                    "registration_number": "12345678",
                }
            ]
        },
    )


class CultivarUpdate(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "examples": [
                {
                    "vegetation_days": 290,
                    "registration_number": "87654321",
                }
            ]
        },
    )

    name: str | None = Field(
        default=None,
        min_length=2,
        max_length=100,
        description="Оновлена назва сорту рослини",
    )
    crop_type: str | None = Field(
        default=None,
        min_length=3,
        max_length=50,
        description="Оновлена культура",
    )
    vegetation_days: int | None = Field(
        default=None,
        ge=30,
        le=365,
        description="Оновлений вегетаційний період у днях (30..365)",
    )
    registration_number: str | None = Field(
        default=None,
        pattern=r"^\d{6,10}$",
        description="Оновлений реєстраційний номер (6-10 цифр)",
    )


class CultivarPublic(CultivarBase):
    model_config = ConfigDict(from_attributes=True, extra="forbid")
    id: int
    description: str | None = None