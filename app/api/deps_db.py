from typing import AsyncIterator
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import SessionFactory

async def get_session() -> AsyncIterator[AsyncSession]:
    async with SessionFactory() as session:
        async with session.begin():
            yield session