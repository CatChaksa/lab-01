from typing import Literal
from pydantic import BaseModel, Field


class CultivarQueryParams(BaseModel):
    crop_type: str | None = Field(None, min_length=3, max_length=50)
    min_vegetation_days: int | None = Field(None, ge=30, le=365)
    max_vegetation_days: int | None = Field(None, ge=30, le=365)
    
    sort: Literal["name", "-name", "vegetation_days", "-vegetation_days"] = "name"
    
    limit: int = Field(20, ge=1, le=100)
    offset: int = Field(0, ge=0)