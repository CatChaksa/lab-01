import pytest
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import SessionFactory
from app.repositories.cultivar import CultivarRepository
from app.models.cultivar import Cultivar

@pytest.mark.asyncio
async def test_cultivar_repository():
    """Тест репозиторію без HTTP-клієнта."""
    async with SessionFactory() as session:
        async with session.begin():
            repo = CultivarRepository(session)
            
            data = {
                "name": "Тестовий репозиторій",
                "crop_type": "Кукурудза",
                "vegetation_days": 120,
                "registration_number": "999999"
            }
            cultivar = await repo.create(data)
            assert cultivar.id is not None
            
            fetched = await repo.get_by_id(cultivar.id)
            assert fetched is not None
            assert fetched.name == "Тестовий репозиторій"
            
            deleted = await repo.delete(cultivar.id)
            assert deleted is True