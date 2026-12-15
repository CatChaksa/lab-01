import pytest
from sqlalchemy import func, select

from app.models.cultivar import Cultivar
from app.models.planting import Planting
from tests.conftest import planting_payload
from app.main import app
from app.services.external_check import get_external_check


class _OkExternalCheck:
    async def check_code(self, code: str) -> bool:
        return True

# ============================================================================
# 1. Межі для Cultivar.vegetation_days (ge=30, le=365)
# ============================================================================

@pytest.mark.parametrize(
    "days, code",
    [
        (29, 422),   # за нижньою межею
        (30, 201),   # мінімум
        (365, 201),  # максимум
        (366, 422),  # за верхньою межею
    ],
    ids=["29-нижче", "30-мінімум", "365-максимум", "366-вище"],
)
async def test_cultivar_vegetation_days_bounds(
    client, db, make_auth_headers, days, code
):
    headers = await make_auth_headers(f"bounds_cult_{days}@test.com")
    if code == 201:
        app.dependency_overrides[get_external_check] = lambda: _OkExternalCheck()
    try:
        res = await client.post(
            "/api/v1/cultivars",
            json={
                "name": "Межовий сорт",
                "crop_type": "Пшениця",
                "vegetation_days": days,
                "registration_number": f"BND{days:04d}",
            },
            headers=headers,
        )
    finally:
        app.dependency_overrides.pop(get_external_check, None)

    assert res.status_code == code
    if code == 422:
        body = res.json()
        assert "type" in body
        assert "title" in body
        assert body["status"] == 422
        assert any(
            "vegetation_days" in str(e.get("loc", [])) for e in body.get("errors", [])
        )


# ============================================================================
# 2. Межі для Cultivar.name (min_length=2, max_length=100)
# ============================================================================

@pytest.mark.parametrize(
    "name, code",
    [
        ("A", 422),        # 1 символ — нижче
        ("AB", 201),       # 2 — мінімум
        ("A" * 100, 201),  # 100 — максимум
        ("A" * 101, 422),  # 101 — вище
    ],
    ids=["1-нижче", "2-мінімум", "100-максимум", "101-вище"],
)
async def test_cultivar_name_bounds(client, db, make_auth_headers, name, code):
    headers = await make_auth_headers(f"bounds_name_{len(name)}@test.com")
    if code == 201:
        app.dependency_overrides[get_external_check] = lambda: _OkExternalCheck()
    try:
        res = await client.post(
            "/api/v1/cultivars",
            json={
                "name": name,
                "crop_type": "Пшениця",
                "vegetation_days": 200,
                "registration_number": f"NMB{len(name):04d}",
            },
            headers=headers,
        )
    finally:
        app.dependency_overrides.pop(get_external_check, None)

    assert res.status_code == code


# ============================================================================
# 3. Межі для Planting.area_hectares (gt=0, le=10000)
# ============================================================================

@pytest.mark.parametrize(
    "area, code",
    [
        (0.0, 422),      # 0 — не дозволено (gt=0)
        (0.1, 201),      # мінімум
        (10000.0, 201),  # максимум
        (10000.1, 422),  # вище
    ],
    ids=["0-не-дозволено", "0.1-мінімум", "10000-максимум", "10000.1-вище"],
)
async def test_planting_area_bounds(
    client, db, make_cultivar, make_auth_headers, area, code
):
    headers = await make_auth_headers(f"bounds_area_{area}@test.com")
    cultivar = await make_cultivar(registration_number=f"AREA{int(area * 10):05d}")

    res = await client.post(
        "/api/v1/plantings",
        json=planting_payload(cultivar.id, area_hectares=area),
        headers=headers,
    )

    assert res.status_code == code
    if code == 422:
        body = res.json()
        assert body["status"] == 422
        assert "type" in body


# ============================================================================
# 4. Межі для Planting.seed_amount_kg (gt=0, le=50000)
# ============================================================================

@pytest.mark.parametrize(
    "seed, code",
    [
        (0.0, 422),
        (0.1, 201),
        (50000.0, 201),
        (50000.1, 422),
    ],
    ids=["0", "0.1", "50000", "50000.1"],
)
async def test_planting_seed_bounds(
    client, db, make_cultivar, make_auth_headers, seed, code
):
    headers = await make_auth_headers(f"bounds_seed_{seed}@test.com")
    cultivar = await make_cultivar(registration_number=f"SEED{int(seed * 10):05d}")

    res = await client.post(
        "/api/v1/plantings",
        json=planting_payload(cultivar.id, seed_amount_kg=seed),
        headers=headers,
    )

    assert res.status_code == code


# ============================================================================
# 5. 409 Conflict — дублікат registration_number
# ============================================================================

async def test_duplicate_registration_409(client, db, make_auth_headers):
    headers = await make_auth_headers("dup@test.com")

    payload = {
        "name": "Дублікат",
        "crop_type": "Пшениця",
        "vegetation_days": 200,
        "registration_number": "DUP00001",
    }

    app.dependency_overrides[get_external_check] = lambda: _OkExternalCheck()
    try:
        res1 = await client.post("/api/v1/cultivars", json=payload, headers=headers)
        assert res1.status_code == 201

        res2 = await client.post("/api/v1/cultivars", json=payload, headers=headers)
    finally:
        app.dependency_overrides.pop(get_external_check, None)

    assert res2.status_code == 409
    assert res2.headers["content-type"] == "application/problem+json"

    body = res2.json()
    assert body["status"] == 409
    assert body["type"].endswith("/duplicate-registration")


# ============================================================================
# 6. 404 Not Found — неіснуючий cultivar_id
# ============================================================================

async def test_not_found_404(client, db, make_auth_headers):
    headers = await make_auth_headers("nf@test.com")

    res = await client.get("/api/v1/cultivars/999999", headers=headers)
    assert res.status_code == 404
    assert res.headers["content-type"] == "application/problem+json"

    body = res.json()
    assert body["status"] == 404
    assert body["type"].endswith("/not-found")


# ============================================================================
# 7. 422 — порожнє тіло / невалідний JSON
# ============================================================================

async def test_empty_body_422(client, db, make_auth_headers):
    headers = await make_auth_headers("empty@test.com")

    res = await client.post("/api/v1/cultivars", json={}, headers=headers)
    assert res.status_code == 422
    assert res.headers["content-type"] == "application/problem+json"
    body = res.json()
    assert body["status"] == 422
    assert "errors" in body


# ============================================================================
# 8. 401 — без токена
# ============================================================================

async def test_unauthorized_401(client, db):
    res = await client.get("/api/v1/cultivars")
    assert res.status_code == 401
    assert res.headers["content-type"] == "application/problem+json"
    body = res.json()
    assert body["status"] == 401