from datetime import datetime
from sqlalchemy import String, Integer, CheckConstraint, Index, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base

class Cultivar(Base):
    __tablename__ = "cultivars"
    
    __table_args__ = (
        CheckConstraint("vegetation_days > 0", name="ck_cultivar_veg_pos"),
        Index("ix_cultivar_crop_veg", "crop_type", "vegetation_days"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    crop_type: Mapped[str] = mapped_column(String(50))
    vegetation_days: Mapped[int]
    registration_number: Mapped[str] = mapped_column(String(20), unique=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    
    plantings: Mapped[list["Planting"]] = relationship(back_populates="cultivar", lazy="raise")