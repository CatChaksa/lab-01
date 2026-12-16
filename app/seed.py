import asyncio
import random
from datetime import datetime, timedelta
from faker import Faker

from app.core.database import SessionFactory
from app.models.cultivar import Cultivar
from app.models.planting import Planting
from app.models.user import User
from app.core.security import get_password_hash


fake = Faker("uk_UA")


async def seed(rows: int = 100_000):
    async with SessionFactory() as session:
        async with session.begin():
            users = []
            for i in range(10):
                u = User(
                    email=f"seed{i}@test.com",
                    pw_hash=get_password_hash("StrongPassword123"),
                    role="user",
                )
                session.add(u)
                users.append(u)
            await session.flush()

            cultivars = []
            for i in range(50):
                c = Cultivar(
                    name=f"Сорт {i} {fake.word()}",
                    crop_type=random.choice(["Пшениця", "Кукурудза", "Соняшник"]),
                    vegetation_days=random.randint(90, 300),
                    registration_number=f"SEED{i:06d}",
                )
                session.add(c)
                cultivars.append(c)
            await session.flush()

            heavy_users = [users[0].id, users[1].id]
            for i in range(rows):
                if i % 100 == 0 and len(heavy_users) < 5:
                    owner = random.choice(users)
                    if owner.id not in heavy_users:
                        heavy_users.append(owner.id)

                owner_id = random.choice(heavy_users) if random.random() < 0.9 else random.choice(users).id
                planting_date = datetime.now() - timedelta(days=random.randint(0, 1500))
                p = Planting(
                    cultivar_id=random.choice(cultivars).id,
                    agronomist_name=fake.name(),
                    planting_date=planting_date.date(),
                    area_hectares=round(random.uniform(1.0, 100.0), 2),
                    seed_amount_kg=round(random.uniform(10.0, 1000.0), 2),
                    status=random.choice(["active", "completed", "cancelled"]),
                    quality_grade="standard",
                    owner_id=owner_id,
                )
                session.add(p)

            print(f"Seed: {rows} plantings, {len(cultivars)} cultivars, {len(users)} users")


if __name__ == "__main__":
    import sys
    rows = int(sys.argv[1]) if len(sys.argv) > 1 else 100_000
    asyncio.run(seed(rows))