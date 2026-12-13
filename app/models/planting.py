from datetime import date, datetime
from sqlalchemy import ForeignKey, String, Float, func, CheckConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base

class Planting(Base):
    __tablename__ = "plantings"
    
    __table_args__ = (
        CheckConstraint("area_hectares > 0", name="ck_planting_area_pos"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    cultivar_id: Mapped[int] = mapped_column(ForeignKey("cultivars.id", ondelete="CASCADE"))
    agronomist_name: Mapped[str] = mapped_column(String(100))
    planting_date: Mapped[date]
    area_hectares: Mapped[float]
    seed_amount_kg: Mapped[float]
    status: Mapped[str] = mapped_column(String(20), default="active")
    quality_grade: Mapped[str] = mapped_column(String(20), default="standard")
    returned_at: Mapped[datetime | None] 
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))

    cultivar: Mapped["Cultivar"] = relationship(back_populates="plantings", lazy="raise")