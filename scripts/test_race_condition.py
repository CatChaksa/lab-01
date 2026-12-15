import asyncio
from datetime import date
from sqlalchemy import select, update
from app.core.database import SessionFactory
from app.models.cultivar import Cultivar
from app.models.planting import Planting

async def try_create_planting(cultivar_id: int, task_id: int):
    async with SessionFactory() as session:
        async with session.begin():
            stmt = select(Cultivar).where(Cultivar.id == cultivar_id)
            result = await session.scalars(stmt)
            cultivar = result.first()
            
            if not cultivar:
                print(f"Задача {task_id}: Сорт не знайдено")
                return

            await asyncio.sleep(0.1)

            p = Planting(
                cultivar_id=cultivar_id,
                agronomist_name=f"Агроном {task_id}",
                planting_date=date(2024, 1, 1), 
                area_hectares=10.0,
                seed_amount_kg=100.0,
                status="active",
                quality_grade="standard"
            )
            session.add(p)
            print(f"Задача {task_id}: Висадку створено")

async def main():
    print("--- Запуск двох паралельних запитів ---")
    await asyncio.gather(
        try_create_planting(1, 1),
        try_create_planting(1, 2)
    )

if __name__ == "__main__":
    asyncio.run(main())