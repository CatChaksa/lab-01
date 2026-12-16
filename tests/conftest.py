import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.api.deps_db import get_session
from app.main import app
from app.models.base import Base
from app.models.cultivar import Cultivar

TEST_DSN = "postgresql+asyncpg://postgres:1q2w3e4r@localhost:5432/seed_lab_test"
assert TEST_DSN.endswith("_test"), "база не тестова"


@pytest.fixture(scope="session")
async def engine():
    e = create_async_engine(TEST_DSN, echo=False)
    async with e.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield e
    await e.dispose()


@pytest.fixture
async def db(engine):
    async with engine.connect() as conn:
        async with conn.begin():
            tables = [t.name for t in reversed(Base.metadata.sorted_tables)]
            if tables:
                quoted = ", ".join(f'"{name}"' for name in tables)
                await conn.execute(text(f"TRUNCATE TABLE {quoted} RESTART IDENTITY CASCADE"))

        trans = await conn.begin()
        session = async_sessionmaker(
            bind=conn,
            class_=AsyncSession,
            expire_on_commit=False,
            join_transaction_mode="create_savepoint",
        )()
        try:
            yield session
        finally:
            await session.close()
            if trans.is_active:
                await trans.rollback()


@pytest.fixture
async def client(db):
    async def override_get_session():
        yield db

    app.dependency_overrides[get_session] = override_get_session
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
    app.dependency_overrides.clear()

@pytest.fixture
def make_cultivar(db):
    async def _make(**kw) -> Cultivar:
        cultivar = Cultivar(
            name=kw.get("name", "Тестовий сорт"),
            crop_type=kw.get("crop_type", "Пшениця"),
            vegetation_days=kw.get("vegetation_days", 120),
            registration_number=kw.get("registration_number", "REG-TEST-001"),
        )
        db.add(cultivar)
        await db.flush()
        return cultivar

    return _make


@pytest.fixture
def make_auth_headers(client):
    async def _make(
        email: str = "agronom@test.com",
        password: str = "StrongPassword123",
    ) -> dict[str, str]:
        await client.post("/api/v1/auth/register", json={"email": email, "password": password})
        login = await client.post(
            "/api/v1/auth/token",
            data={"username": email, "password": password},
        )
        assert login.status_code == 200
        token = login.json()["access_token"]
        return {"Authorization": f"Bearer {token}"}

    return _make


def planting_payload(cultivar_id: int, **overrides) -> dict:
    data = {
        "cultivar_id": cultivar_id,
        "agronomist_name": "Іваненко Іван Іванович",
        "planting_date": "2026-05-10",
        "area_hectares": 15.5,
        "seed_amount_kg": 250.0,
        "status": "active",
    }
    data.update(overrides)
    return data