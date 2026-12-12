import asyncio
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from app.core.database import SessionFactory
from app.models.cultivar import Cultivar

async def test_n_plus_one():
    async with SessionFactory() as session:
        print("\n--- БЕЗ selectinload (проблема N+1) ---")
        stmt = select(Cultivar).limit(10)
        result = await session.scalars(stmt)
        cultivars = list(result)

        try:
            for c in cultivars:
                count = len(c.plantings) 
                print(f"Сорт {c.name} має {count} висадок")
        except Exception as e:
            print(f"ПОМИЛКА: {type(e).__name__}: {e}")
            print("Це і є захист від N+1! Ми забули сказати, які зв'язки завантажити.")

        print("\n--- З selectinload (виправлено) ---")
        stmt2 = select(Cultivar).options(selectinload(Cultivar.plantings)).limit(10)
        result2 = await session.scalars(stmt2)
        cultivars2 = list(result2)
        
        for c in cultivars2:
            count = len(c.plantings)
            print(f"Сорт {c.name} має {count} висадок")

if __name__ == "__main__":
    asyncio.run(test_n_plus_one())