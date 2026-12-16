import argparse
import asyncio
import os
import random
from datetime import date, timedelta
from uuid import uuid4

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

import app.core.security as security_mod
from app.core.database import SessionFactory
from app.models.cultivar import Cultivar
from app.models.planting import Planting
from app.models.user import User

DEFAULT_SEED_EMAIL = "seed-owner@example.com"
DEFAULT_SEED_PASSWORD = "SeedUser123!"


def _get_password_hasher():
    for attr_name in ("hash_password", "get_password_hash", "pwd_context"):
        obj = getattr(security_mod, attr_name, None)
        if callable(obj):
            return obj
        if obj is not None and hasattr(obj, "hash"):
            return obj.hash

    for name in dir(security_mod):
        if "hash" in name.lower():
            candidate = getattr(security_mod, name)
            if callable(candidate):
                return candidate

    raise ImportError("Не знайдено функції хешування пароля в app.core.security.")


async def _resolve_owner_id(session: AsyncSession, owner_id: int | None) -> int:
    if owner_id is not None:
        user = await session.scalar(select(User).where(User.id == owner_id))
        if user is None:
            raise ValueError(f"Користувача з id={owner_id} не знайдено в таблиці users.")
        return user.id

    existing_user = await session.scalar(select(User).order_by(User.id.asc()).limit(1))
    if existing_user is not None:
        return existing_user.id

    seed_email = os.getenv("SEED_USER_EMAIL", DEFAULT_SEED_EMAIL)
    seed_password = os.getenv("SEED_USER_PASSWORD", DEFAULT_SEED_PASSWORD)
    hasher = _get_password_hasher()

    new_user = User(
        email=seed_email,
        pw_hash=hasher(seed_password),
        role="user",
        is_active=True,
    )
    session.add(new_user)
    await session.flush()
    return new_user.id


async def _ensure_cultivars(session: AsyncSession, target_count: int) -> list[Cultivar]:
    existing = list((await session.scalars(select(Cultivar).order_by(Cultivar.id.asc()))).all())
    if len(existing) >= target_count:
        return existing[:target_count]

    needed = target_count - len(existing)
    start_idx = len(existing)
    crops = ["Пшениця", "Кукурудза", "Соняшник", "Ячмінь"]

    for offset in range(needed):
        idx = start_idx + offset
        cultivar = Cultivar(
            name=f"Сорт {idx}",
            crop_type=crops[idx % len(crops)],
            vegetation_days=random.randint(90, 300),
            registration_number=f"REG-{uuid4().hex[:8].upper()}",
        )
        session.add(cultivar)
        existing.append(cultivar)

    await session.flush()
    return existing


async def seed_data(
    cultivar_count: int = 10,
    planting_count: int = 2000,
    owner_id: int | None = None,
) -> None:
    async with SessionFactory() as session:
        async with session.begin():
            resolved_owner_id = await _resolve_owner_id(session, owner_id)
            cultivars = await _ensure_cultivars(session, cultivar_count)

            existing_plantings = int(
                (
                    await session.execute(
                        select(func.count(Planting.id)).where(Planting.owner_id == resolved_owner_id)
                    )
                ).scalar_one()
                or 0
            )

            to_create = max(0, planting_count - existing_plantings)
            statuses = ["active", "completed", "cancelled"]
            grades = ["standard", "elite", "reproductive"]

            for i in range(to_create):
                chosen_cultivar = random.choice(cultivars)
                status_val = random.choices(statuses, weights=[0.75, 0.15, 0.10], k=1)[0]
                returned_at = None
                if status_val == "completed":
                    returned_at = date.today() - timedelta(days=random.randint(1, 30))

                planting = Planting(
                    cultivar_id=chosen_cultivar.id,
                    owner_id=resolved_owner_id,
                    agronomist_name=f"Агроном {i % 50}",
                    planting_date=date.today() - timedelta(days=random.randint(1, 120)),
                    area_hectares=round(random.uniform(1.0, 100.0), 2),
                    seed_amount_kg=round(random.uniform(10.0, 1000.0), 2),
                    status=status_val,
                    quality_grade=random.choice(grades),
                    returned_at=returned_at,
                )
                session.add(planting)

    print(
        f"База готова: сортів={len(cultivars)}, висадок для owner_id={resolved_owner_id} "
        f"(створено нових={to_create}, всього={existing_plantings + to_create})"
    )


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Наповнення бази даними для Seed Laboratory.")
    parser.add_argument("--cultivars", type=int, default=10, help="Кількість сортів (за замовчуванням 10).")
    parser.add_argument("--plantings", type=int, default=2000, help="Цільова кількість висадок (за замовчуванням 2000).")
    parser.add_argument("--owner-id", type=int, default=None, help="ID користувача-власника висадок.")
    return parser.parse_args()


if __name__ == "__main__":
    args = _parse_args()
    asyncio.run(
        seed_data(
            cultivar_count=args.cultivars,
            planting_count=args.plantings,
            owner_id=args.owner_id,
        )
    )