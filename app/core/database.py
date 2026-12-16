from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from app.core.config import settings
from app.core.profiling import install_sql_counter

engine = create_async_engine(
    settings.database_url.get_secret_value(),
    echo=True,
    pool_size=10,
    max_overflow=5,
    pool_pre_ping=True,
)
install_sql_counter(engine.sync_engine)

SessionFactory = async_sessionmaker(
    engine, class_=AsyncSession, expire_on_commit=False
)