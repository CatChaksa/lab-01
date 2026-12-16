from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import cultivars_cache, cultivars_list_key
from app.models.cultivar import Cultivar

CULTIVARS_CACHE_PREFIX = "cultivars:v1:"


class CultivarRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_all(self, limit: int, offset: int) -> list[Cultivar]:
        cache_key = cultivars_list_key(limit=limit, offset=offset)
        hit, cached_items = cultivars_cache.get(cache_key)
        if hit and cached_items is not None:
            return list(cached_items)

        stmt = select(Cultivar).limit(limit).offset(offset)
        result = await self.session.scalars(stmt)
        items = list(result)
        cultivars_cache.set(cache_key, items)
        return items

    async def get_by_id(self, cultivar_id: int) -> Cultivar | None:
        return await self.session.get(Cultivar, cultivar_id)

    async def create(self, data: dict) -> Cultivar:
        cultivar = Cultivar(**data)
        self.session.add(cultivar)
        await self.session.flush()
        cultivars_cache.invalidate_prefix(CULTIVARS_CACHE_PREFIX)
        return cultivar

    async def update(self, cultivar_id: int, data: dict) -> Cultivar | None:
        cultivar = await self.get_by_id(cultivar_id)
        if not cultivar:
            return None
        for key, value in data.items():
            setattr(cultivar, key, value)
        await self.session.flush()
        cultivars_cache.invalidate_prefix(CULTIVARS_CACHE_PREFIX)
        return cultivar

    async def delete(self, cultivar_id: int) -> bool:
        cultivar = await self.get_by_id(cultivar_id)
        if not cultivar:
            return False
        await self.session.delete(cultivar)
        await self.session.flush()
        cultivars_cache.invalidate_prefix(CULTIVARS_CACHE_PREFIX)
        return True