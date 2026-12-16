from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base

class Agronomist(Base):
    __tablename__ = "agronomists"
    
    id: Mapped[int] = mapped_column(primary_key=True)
    full_name: Mapped[str] = mapped_column(String(100))
    qualification: Mapped[str | None] = mapped_column(String(50))