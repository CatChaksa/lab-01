from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.cultivar import Cultivar

class CultivarRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_all(self, limit: int, offset: int) -> list[Cultivar]:
        stmt = select(Cultivar).limit(limit).offset(offset)
        result = await self.session.scalars(stmt)
        return list(result)

    async def get_by_id(self, cultivar_id: int) -> Cultivar | None:
        return await self.session.get(Cultivar, cultivar_id)

    async def create(self, data: dict) -> Cultivar:
        cultivar = Cultivar(**data)
        self.session.add(cultivar)
        await self.session.flush() # Щоб отримати id
        return cultivar

    async def update(self, cultivar_id: int, data: dict) -> Cultivar | None:
        cultivar = await self.get_by_id(cultivar_id)
        if not cultivar:
            return None
        for key, value in data.items():
            setattr(cultivar, key, value)
        await self.session.flush()
        return cultivar

    async def delete(self, cultivar_id: int) -> bool:
        cultivar = await self.get_by_id(cultivar_id)
        if not cultivar:
            return False
        await self.session.delete(cultivar)
        await self.session.flush()
        return True