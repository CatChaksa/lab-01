import pytest
from app.models.cultivar import Cultivar
from app.models.planting import Planting


@pytest.fixture
def make_cultivar(db):
    async def _make(**kw):
        cultivar = Cultivar(
            name=kw.get("name", "Тестовий сорт"),
            crop_type=kw.get("crop_type", "Пшениця"),
            vegetation_days=kw.get("vegetation_days", 200),
            registration_number=kw.get("registration_number", "FACT0001"),
        )
        db.add(cultivar)
        await db.flush()
        return cultivar
    return _make


@pytest.fixture
def make_planting(db):
    async def _make(cultivar_id: int, **kw):
        planting = Planting(
            cultivar_id=cultivar_id,
            agronomist_name=kw.get("agronomist_name", "Іваненко Іван Іванович"),
            planting_date=kw.get("planting_date", "2026-05-10"),
            area_hectares=kw.get("area_hectares", 15.5),
            seed_amount_kg=kw.get("seed_amount_kg", 250.0),
            status=kw.get("status", "active"),
            quality_grade=kw.get("quality_grade", "standard"),
        )
        db.add(planting)
        await db.flush()
        return planting
    return _make