import base64
from datetime import date
import json

from sqlalchemy import select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession

from app.errors import ValidationError
from app.models.planting import Planting


def encode_planting_cursor(planting_date: date, planting_id: int) -> str:
    payload = json.dumps({"d": planting_date.isoformat(), "id": planting_id}, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(payload).decode("ascii")


def decode_planting_cursor(cursor: str) -> tuple[date, int]:
    try:
        raw = base64.urlsafe_b64decode(cursor.encode("ascii"))
        data = json.loads(raw.decode("utf-8"))
        parsed_date = date.fromisoformat(data["d"])
        parsed_id = int(data["id"])
        if parsed_id < 1:
            raise ValueError("id must be >= 1")
        return parsed_date, parsed_id
    except Exception as exc:
        raise ValidationError(detail="Некоректний формат курсора пагінації") from exc


class PlantingRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_all(self, user_id: int, limit: int, offset: int, is_admin: bool = False) -> list[Planting]:
        stmt = select(Planting)
        if not is_admin:
            stmt = stmt.where(Planting.owner_id == user_id)
        stmt = stmt.limit(limit).offset(offset)
        result = await self.session.scalars(stmt)
        return list(result)

    async def get_cursor_page(
        self,
        user_id: int,
        limit: int,
        after_cursor: str | None = None,
        is_admin: bool = False,
    ) -> tuple[list[Planting], str | None, bool]:
        stmt = select(Planting)
        if not is_admin:
            stmt = stmt.where(Planting.owner_id == user_id)

        if after_cursor is not None:
            cursor_date, cursor_id = decode_planting_cursor(after_cursor)
            stmt = stmt.where(
                tuple_(Planting.planting_date, Planting.id) > (cursor_date, cursor_id)
            )

        stmt = stmt.order_by(Planting.planting_date.asc(), Planting.id.asc()).limit(limit + 1)
        result = await self.session.scalars(stmt)
        rows = list(result)

        has_more = len(rows) > limit
        items = rows[:limit]
        next_cursor = (
            encode_planting_cursor(items[-1].planting_date, items[-1].id)
            if has_more and items
            else None
        )
        return items, next_cursor, has_more

    async def get_by_id(self, planting_id: int, user_id: int, is_admin: bool = False) -> Planting | None:
        stmt = select(Planting).where(Planting.id == planting_id)
        if not is_admin:
            stmt = stmt.where(Planting.owner_id == user_id)
        return await self.session.scalar(stmt)

    async def create(self, data: dict, owner_id: int) -> Planting:
        planting = Planting(**data, owner_id=owner_id)
        self.session.add(planting)
        await self.session.flush()
        return planting

    async def update(self, planting_id: int, user_id: int, data: dict, is_admin: bool = False) -> Planting | None:
        planting = await self.get_by_id(planting_id, user_id, is_admin=is_admin)
        if not planting:
            return None
        for key, value in data.items():
            setattr(planting, key, value)
        await self.session.flush()
        return planting

    async def delete(self, planting_id: int, user_id: int, is_admin: bool = False) -> bool:
        planting = await self.get_by_id(planting_id, user_id, is_admin=is_admin)
        if not planting:
            return False
        await self.session.delete(planting)
        await self.session.flush()
        return True