from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UserBase(BaseModel):
    email: EmailStr = Field(..., description="Електронна пошта користувача")


class UserCreate(UserBase):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "email": "agronom@example.com",
                    "password": "StrongPassword123",
                }
            ]
        }
    )

    password: str = Field(
        ...,
        min_length=8,
        max_length=100,
        description="Пароль (мінімум 8 символів)",
    )


class UserPublic(UserBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    role: str
    is_active: bool