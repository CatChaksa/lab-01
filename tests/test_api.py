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


@pytest.mark.asyncio
async def test_create_cultivar(client):
    response = await client.post(
        "/api/v1/cultivars",
        json={"name": "Тестовий сорт", "crop_type": "Пшениця", "vegetation_days": 200, "registration_number": "123456"},
        headers={"X-Token": "test"}
    )
    assert response.status_code == 201
    assert "id" in response.json()


@pytest.mark.asyncio
async def test_response_has_no_internal_fields(client):
    response = await client.post(
        "/api/v1/cultivars",
        json={"name": "Тест", "crop_type": "Пшениця", "vegetation_days": 200, "registration_number": "123456"},
        headers={"X-Token": "test"}
    )
    data = response.json()
    assert "created_at" not in data
    assert "id" in data


@pytest.mark.asyncio
async def test_create_cultivar_invalid_bound(client):
    response = await client.post(
        "/api/v1/cultivars",
        json={"name": "Тест", "crop_type": "Пшениця", "vegetation_days": 400, "registration_number": "123456"},
        headers={"X-Token": "test"}
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_create_cultivar_extra_field(client):
    response = await client.post(
        "/api/v1/cultivars",
        json={"name": "Тест", "crop_type": "Пшениця", "vegetation_days": 200, "registration_number": "123456", "extra": "field"},
        headers={"X-Token": "test"}
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_get_cultivar_not_found(client):
    response = await client.get("/api/v1/cultivars/9999")
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_delete_cultivar(client):
    res = await client.post(
        "/api/v1/cultivars",
        json={"name": "Видалити", "crop_type": "Пшениця", "vegetation_days": 200, "registration_number": "123456"},
        headers={"X-Token": "test"}
    )
    cid = res.json()["id"]
    response = await client.delete(f"/api/v1/cultivars/{cid}", headers={"X-Token": "test"})
    assert response.status_code == 204


@pytest.mark.asyncio
async def test_patch_cultivar_keeps_fields(client):
    res = await client.post(
        "/api/v1/cultivars",
        json={"name": "Оригінал", "crop_type": "Пшениця", "vegetation_days": 200, "registration_number": "123456"},
        headers={"X-Token": "test"}
    )
    cid = res.json()["id"]
    await client.patch(f"/api/v1/cultivars/{cid}", json={"vegetation_days": 250}, headers={"X-Token": "test"})
    res2 = await client.get(f"/api/v1/cultivars/{cid}")
    assert res2.json()["name"] == "Оригінал"


@pytest.mark.asyncio
async def test_unauthorized(client):
    response = await client.post("/api/v1/cultivars", json={})
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_invalid_id_type(client):
    response = await client.get("/api/v1/cultivars/abc")
    assert response.status_code == 422


def test_layer_imports():
    import os
    for root, _, files in os.walk("app"):
        for file in files:
            if file.endswith(".py"):
                path = os.path.join(root, file)
                with open(path, "r", encoding="utf-8") as f:
                    content = f.read()
                    if "api" in root:
                        assert "sqlalchemy" not in content
                    if "services" in root:
                        assert "fastapi" not in content


@pytest.mark.asyncio
async def test_create_planting(client):
    response = await client.post(
        "/api/v1/plantings",
        json={"cultivar_id": 1, "agronomist_name": "Іваненко", "planting_date": "2024-01-01", "area_hectares": 10, "seed_amount_kg": 100},
        headers={"X-Token": "test"}
    )
    assert response.status_code == 201


@pytest.mark.asyncio
async def test_planting_unauthorized(client):
    response = await client.get("/api/v1/plantings")
    assert response.status_code == 401