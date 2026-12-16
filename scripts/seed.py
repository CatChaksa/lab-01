import asyncio
import random
from datetime import date, timedelta
from app.core.database import SessionFactory
from app.models.cultivar import Cultivar
from app.models.planting import Planting
from app.models.agronomist import Agronomist

async def seed_data():
    async with SessionFactory() as session:
        async with session.begin():
            cultivars = []
            for i in range(10):
                c = Cultivar(
                    name=f"Сорт {i}",
                    crop_type="Пшениця" if i % 2 == 0 else "Кукурудза",
                    vegetation_days=random.randint(100, 300),
                    registration_number=f"REG{i:04d}"
                )
                session.add(c)
                cultivars.append(c)
            await session.flush()

            for i in range(2000):
                p = Planting(
                    cultivar_id=random.choice(cultivars).id,
                    agronomist_name=f"Агроном {i % 50}",
                    planting_date=date.today() - timedelta(days=random.randint(1, 100)),
                    area_hectares=random.uniform(1.0, 100.0),
                    seed_amount_kg=random.uniform(10.0, 1000.0),
                    status="active",
                    quality_grade="standard"
                )
                session.add(p)
            
            print("База наповнена: 10 сортів, 2000 висадок")

if __name__ == "__main__":
    asyncio.run(seed_data())