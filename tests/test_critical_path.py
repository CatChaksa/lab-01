import pytest
from sqlalchemy import func, select

from app.models.cultivar import Cultivar
from app.models.planting import Planting
from app.models.refresh_token import RefreshToken
from app.models.user import User
from tests.conftest import planting_payload
from app.main import app
from app.services.external_check import get_external_check


class _OkExternalCheck:
    async def check_code(self, code: str) -> bool:
        return True

async def test_auth_register(client, db):
    res = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "reg@test.com",
            "password": "StrongPassword123",
        },
    )

    assert res.status_code == 201
    body = res.json()
    assert set(body) == {"id", "email", "role", "is_active"}
    assert "pw_hash" not in body
    assert "password" not in body
    assert body["email"] == "reg@test.com"
    assert body["role"] == "user"

    total = await db.scalar(select(func.count()).select_from(User))
    assert total == 1

    user = await db.scalar(select(User).where(User.email == "reg@test.com"))
    assert user is not None
    assert user.pw_hash.startswith("$argon2id$")


async def test_auth_login(client, db):
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "login@test.com",
            "password": "StrongPassword123",
        },
    )

    res = await client.post(
        "/api/v1/auth/token",
        data={
            "username": "login@test.com",
            "password": "StrongPassword123",
        },
    )

    assert res.status_code == 200
    body = res.json()
    assert set(body) == {"access_token", "refresh_token", "token_type", "expires_in"}
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == 900

    total = await db.scalar(select(func.count()).select_from(RefreshToken))
    assert total == 1


async def test_cultivar_create(client, db, make_auth_headers):
    headers = await make_auth_headers("cult@test.com")
    app.dependency_overrides[get_external_check] = lambda: _OkExternalCheck()
    try:
        res = await client.post(
            "/api/v1/cultivars",
            json={
                "name": "Критичний сорт",
                "crop_type": "Пшениця",
                "vegetation_days": 200,
                "registration_number": "CRIT0001",
            },
            headers=headers,
        )
    finally:
        app.dependency_overrides.pop(get_external_check, None)

    assert res.status_code == 201
    body = res.json()
    assert set(body) == {
        "id",
        "name",
        "crop_type",
        "vegetation_days",
        "registration_number",
        "description",
    }
    assert body["name"] == "Критичний сорт"
    assert body["registration_number"] == "CRIT0001"

    cid = body["id"]
    location = res.headers["Location"]
    assert location == f"/api/v1/cultivars/{cid}"

    fetched = await client.get(location, headers=headers)
    assert fetched.status_code == 200
    assert fetched.json()["id"] == cid

    total = await db.scalar(select(func.count()).select_from(Cultivar))
    assert total == 1

PLANTING_PUBLIC_FIELDS = {
    "id",
    "cultivar_id",
    "agronomist_name",
    "planting_date",
    "area_hectares",
    "seed_amount_kg",
    "status",
    "created_at",
}


async def test_planting_create(client, db, make_cultivar, make_auth_headers):
    headers = await make_auth_headers("plant@test.com")
    cultivar = await make_cultivar(registration_number="PLANT0001")

    res = await client.post(
        "/api/v1/plantings",
        json=planting_payload(cultivar.id),
        headers=headers,
    )

    assert res.status_code == 201
    body = res.json()
    assert set(body) == PLANTING_PUBLIC_FIELDS
    assert body["cultivar_id"] == cultivar.id
    assert body["status"] == "active"

    if "Location" in res.headers:
        fetched = await client.get(res.headers["Location"], headers=headers)
        assert fetched.status_code == 200
        assert fetched.json()["id"] == body["id"]

    total = await db.scalar(select(func.count()).select_from(Planting))
    assert total == 1


async def test_planting_update(client, db, make_cultivar, make_auth_headers):
    headers = await make_auth_headers("upd@test.com")
    cultivar = await make_cultivar(registration_number="UPD0001")

    create = await client.post(
        "/api/v1/plantings",
        json=planting_payload(cultivar.id),
        headers=headers,
    )
    assert create.status_code == 201
    pid = create.json()["id"]

    res = await client.patch(
        f"/api/v1/plantings/{pid}",
        json={"area_hectares": 20.0},
        headers=headers,
    )

    assert res.status_code == 200
    body = res.json()
    assert set(body) == PLANTING_PUBLIC_FIELDS
    assert body["area_hectares"] == 20.0
    assert body["agronomist_name"] == "Іваненко Іван Іванович"
    assert body["status"] == "active"

    planting = await db.scalar(select(Planting).where(Planting.id == pid))
    assert planting is not None
    assert planting.area_hectares == 20.0


async def test_planting_delete(client, db, make_cultivar, make_auth_headers):
    headers = await make_auth_headers("del@test.com")
    cultivar = await make_cultivar(registration_number="DEL0001")

    create = await client.post(
        "/api/v1/plantings",
        json=planting_payload(cultivar.id),
        headers=headers,
    )
    assert create.status_code == 201
    pid = create.json()["id"]

    res = await client.delete(f"/api/v1/plantings/{pid}", headers=headers)
    assert res.status_code == 204

    res2 = await client.delete(f"/api/v1/plantings/{pid}", headers=headers)
    assert res2.status_code == 404

    total = await db.scalar(select(func.count()).select_from(Planting))
    assert total == 0