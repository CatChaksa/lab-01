import pytest
from httpx import AsyncClient, ASGITransport
from app.main import app
from app.repos.memory import cultivars_db, plantings_db

@pytest.fixture
async def client():
    cultivars_db.clear()
    plantings_db.clear()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

# 1. ТЕСТИ НА ІДЕМПОТЕНТНІСТЬ

@pytest.mark.asyncio
async def test_delete_is_idempotent(client):
    res = await client.post(
        "/api/v1/cultivars",
        json={"name": "Для видалення", "crop_type": "Пшениця", "vegetation_days": 200, "registration_number": "999999"},
        headers={"X-Token": "test"}
    )
    cid = res.json()["id"]

    first = await client.delete(f"/api/v1/cultivars/{cid}", headers={"X-Token": "test"})
    assert first.status_code == 204

    second = await client.delete(f"/api/v1/cultivars/{cid}", headers={"X-Token": "test"})
    assert second.status_code == 204
    assert second.content == b""

# 2. ТЕСТИ НА 409 CONFLICT

@pytest.mark.asyncio
async def test_create_duplicate_cultivar_returns_409(client):
    payload = {
        "name": "Унікальний сорт",
        "crop_type": "Пшениця",
        "vegetation_days": 200,
        "registration_number": "111111"
    }
    res1 = await client.post("/api/v1/cultivars", json=payload, headers={"X-Token": "test"})
    assert res1.status_code == 201

    res2 = await client.post("/api/v1/cultivars", json=payload, headers={"X-Token": "test"})
    assert res2.status_code == 409
    assert "вже існує" in res2.json()["detail"]


@pytest.mark.asyncio
async def test_patch_completed_planting_returns_409(client):
    res = await client.post(
        "/api/v1/plantings",
        json={
            "cultivar_id": 1,
            "agronomist_name": "Іваненко",
            "planting_date": "2024-01-01",
            "area_hectares": 10,
            "seed_amount_kg": 100,
            "status": "completed"
        },
        headers={"X-Token": "test"}
    )
    pid = res.json()["id"]

    response = await client.patch(
        f"/api/v1/plantings/{pid}",
        json={"area_hectares": 20},
        headers={"X-Token": "test"}
    )
    assert response.status_code == 409
    assert "завершену" in response.json()["detail"]

# 3. ТЕСТИ НА КОЛЕКЦІЮ (ФІЛЬТРИ ТА ПАГІНАЦІЯ)

@pytest.mark.asyncio
async def test_collection_filters_and_pagination(client):
    await client.post("/api/v1/cultivars", json={"name": "Сорт А", "crop_type": "Пшениця", "vegetation_days": 100, "registration_number": "100001"}, headers={"X-Token": "test"})
    await client.post("/api/v1/cultivars", json={"name": "Сорт Б", "crop_type": "Кукурудза", "vegetation_days": 150, "registration_number": "100002"}, headers={"X-Token": "test"})
    await client.post("/api/v1/cultivars", json={"name": "Сорт В", "crop_type": "Пшениця", "vegetation_days": 200, "registration_number": "100003"}, headers={"X-Token": "test"})

    res = await client.get("/api/v1/cultivars?crop_type=Пшениця")
    assert res.status_code == 200
    data = res.json()
    assert len(data) >= 2
    for item in data:
        assert item["crop_type"] == "Пшениця"

    res2 = await client.get("/api/v1/cultivars?min_vegetation_days=120")
    assert res2.status_code == 200
    for item in res2.json():
        assert item["vegetation_days"] >= 120

    res3 = await client.get("/api/v1/cultivars?limit=1&offset=0")
    assert res3.status_code == 200
    assert len(res3.json()) == 1


@pytest.mark.asyncio
async def test_collection_invalid_limit_returns_422(client):
    res = await client.get("/api/v1/cultivars?limit=0")
    assert res.status_code == 422


@pytest.mark.asyncio
async def test_collection_invalid_sort_returns_422(client):
    res = await client.get("/api/v1/cultivars?sort=invalid_column")
    assert res.status_code == 422