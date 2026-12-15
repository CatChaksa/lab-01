import pytest
from sqlalchemy import func, select

from app.models.cultivar import Cultivar


@pytest.mark.asyncio
async def test_isolation_first(db):
    cultivar = Cultivar(
        name="Ізоляція 1",
        crop_type="Пшениця",
        vegetation_days=200,
        registration_number="ISO00001",
    )
    db.add(cultivar)
    await db.flush()
    assert cultivar.id == 1
    total = await db.scalar(select(func.count()).select_from(Cultivar))
    assert total == 1


@pytest.mark.asyncio
async def test_isolation_second(db):
    cultivar = Cultivar(
        name="Ізоляція 2",
        crop_type="Пшениця",
        vegetation_days=200,
        registration_number="ISO00002",
    )
    db.add(cultivar)
    await db.flush()
    assert cultivar.id == 1
    total = await db.scalar(select(func.count()).select_from(Cultivar))
    assert total == 1