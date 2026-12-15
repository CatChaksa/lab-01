import pytest
from sqlalchemy import select

from app.models.user import User
from tests.conftest import planting_payload


@pytest.mark.parametrize(
    "role, expected_read, expected_patch, expected_delete",
    [
        ("owner", 200, 200, 204),
        ("stranger", 404, 404, 404),
        ("admin", 200, 200, 204),
    ],
    ids=["owner", "stranger", "admin"],
)
async def test_planting_access_matrix(
    client,
    db,
    make_cultivar,
    make_auth_headers,
    role,
    expected_read,
    expected_patch,
    expected_delete,
):
    owner_headers = await make_auth_headers("owner@test.com")
    cultivar = await make_cultivar(registration_number="MATRIX01")

    create = await client.post(
        "/api/v1/plantings",
        json=planting_payload(cultivar.id),
        headers=owner_headers,
    )
    assert create.status_code == 201
    pid = create.json()["id"]

    if role == "owner":
        headers = owner_headers
    elif role == "stranger":
        headers = await make_auth_headers("stranger@test.com")
    elif role == "admin":
        admin_headers = await make_auth_headers("admin@test.com")
        user = await db.scalar(select(User).where(User.email == "admin@test.com"))
        assert user is not None
        user.role = "admin"
        await db.flush()
        headers = admin_headers
    else:
        raise ValueError(f"Unknown role: {role}")

    res = await client.get(f"/api/v1/plantings/{pid}", headers=headers)
    assert res.status_code == expected_read

    listed_before = await client.get("/api/v1/plantings", headers=headers)
    assert listed_before.status_code == 200
    if role in ("owner", "admin"):
        assert any(item["id"] == pid for item in listed_before.json())
    else:
        assert all(item["id"] != pid for item in listed_before.json())

    res = await client.patch(
        f"/api/v1/plantings/{pid}",
        json={"area_hectares": 25.0},
        headers=headers,
    )
    assert res.status_code == expected_patch

    res = await client.delete(f"/api/v1/plantings/{pid}", headers=headers)
    assert res.status_code == expected_delete

    if role in ("owner", "admin"):
        listed_after = await client.get("/api/v1/plantings", headers=headers)
        assert listed_after.status_code == 200
        assert all(item["id"] != pid for item in listed_after.json())


async def test_anonymous_401(client):
    res = await client.get("/api/v1/plantings")
    assert res.status_code == 401

    res = await client.get("/api/v1/cultivars")
    assert res.status_code == 401


async def test_cross_user_collection_isolation(client, make_cultivar, make_auth_headers):
    h1 = await make_auth_headers("user1@test.com")
    h2 = await make_auth_headers("user2@test.com")

    cultivar = await make_cultivar(registration_number="ISOCOLL01")

    r_create1 = await client.post(
        "/api/v1/plantings", json=planting_payload(cultivar.id), headers=h1
    )
    assert r_create1.status_code == 201

    r_create2a = await client.post(
        "/api/v1/plantings", json=planting_payload(cultivar.id), headers=h2
    )
    r_create2b = await client.post(
        "/api/v1/plantings", json=planting_payload(cultivar.id), headers=h2
    )
    assert r_create2a.status_code == 201
    assert r_create2b.status_code == 201

    r1 = await client.get("/api/v1/plantings", headers=h1)
    r2 = await client.get("/api/v1/plantings", headers=h2)

    assert r1.status_code == 200
    assert r2.status_code == 200
    assert len(r1.json()) == 1
    assert len(r2.json()) == 2