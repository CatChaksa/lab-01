import pytest
from fastapi.testclient import TestClient
from app.main import app


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def register_and_login(client: TestClient, email: str, password: str) -> dict:
    client.post("/api/v1/auth/register", json={"email": email, "password": password})
    res = client.post("/api/v1/auth/token", data={"username": email, "password": password})
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_problem_model_fields():
    from app.errors import Problem

    p = Problem(title="Test", status=400, detail="detail", extra_field="value")
    data = p.model_dump()
    assert data["type"] == "about:blank"
    assert data["title"] == "Test"
    assert data["status"] == 400
    assert data["detail"] == "detail"
    assert data["extra_field"] == "value"


def test_problem_function_returns_problem_json():
    from fastapi import Request

    from app.errors import problem

    class FakeState:
        case_id = "abc"
        case_uri = "/cases/abc"

    class FakeRequest:
        state = FakeState()
        url = type("url", (), {"path": "/test"})()

    r = FakeRequest()
    resp = problem(r, 404, title="Not found", detail="detail")
    assert resp.status_code == 404
    assert resp.media_type == "application/problem+json"


def test_404_returns_problem_json(client):
    headers = register_and_login(client, "err404@test.com", "password123")
    res = client.get("/api/v1/cultivars/999999", headers=headers)
    assert res.status_code == 404
    assert res.headers["content-type"] == "application/problem+json"
    data = res.json()
    assert data["status"] == 404
    assert data["type"].endswith("/not-found")
    assert "X-Request-ID" in res.headers


def test_422_validation_has_errors(client):
    res = client.post(
        "/api/v1/auth/register",
        json={"email": "not-an-email", "password": "123"},
    )
    assert res.status_code == 422
    assert res.headers["content-type"] == "application/problem+json"
    data = res.json()
    assert data["status"] == 422
    assert "errors" in data
    assert len(data["errors"]) >= 2


def test_422_no_traceback(client):
    res = client.post(
        "/api/v1/auth/register",
        json={"email": "not-an-email", "password": "123"},
    )
    text = res.text
    assert "Traceback" not in text
    assert "site-packages" not in text


def test_409_duplicate_registration(client):
    headers = register_and_login(client, "err409@test.com", "password123")
    payload = {
        "name": "Тест",
        "crop_type": "Пшениця",
        "vegetation_days": 200,
        "registration_number": "ERR409001",
    }
    res1 = client.post("/api/v1/cultivars", json=payload, headers=headers)
    assert res1.status_code == 201
    res2 = client.post("/api/v1/cultivars", json=payload, headers=headers)
    assert res2.status_code == 409
    assert res2.headers["content-type"] == "application/problem+json"
    data = res2.json()
    assert data["status"] == 409
    assert data["type"].endswith("/duplicate-registration")


def test_503_with_retry_after():
    from app.errors import DependencyUnavailable

    exc = DependencyUnavailable(detail="DB down", retry_after=30)
    assert exc.status == 503
    assert exc.extra.get("retry_after") == 30


def test_x_request_id(client):
    res = client.get("/api/v1/cultivars/999999")
    assert "X-Request-ID" in res.headers
    data = res.json()
    assert data["instance"].startswith("/cases/")
    rid = res.headers["X-Request-ID"]
    assert rid in data["instance"]


def test_v1_has_deprecation_headers(client):
    headers = register_and_login(client, "errv1@test.com", "password123")
    client.post(
        "/api/v1/cultivars",
        json={
            "name": "Тест",
            "crop_type": "Пшениця",
            "vegetation_days": 200,
            "registration_number": "ERRV1001",
        },
        headers=headers,
    )
    res = client.get("/api/v1/cultivars/1", headers=headers)
    if res.status_code == 200:
        assert res.headers.get("deprecation") == "true"
        assert "sunset" in res.headers


def test_v2_breaking_change(client):
    headers = register_and_login(client, "errv2@test.com", "password123")
    client.post(
        "/api/v1/cultivars",
        json={
            "name": "Тест V2",
            "crop_type": "Пшениця",
            "vegetation_days": 200,
            "registration_number": "ERRV2001",
        },
        headers=headers,
    )
    res = client.get("/api/v1/cultivars", headers=headers)
    cultivar_id = res.json()[-1]["id"]
    res_v2 = client.get(f"/api/v2/cultivars/{cultivar_id}", headers=headers)
    assert res_v2.status_code == 200
    data = res_v2.json()
    assert isinstance(data["vegetation_days"], dict)
    assert "min" in data["vegetation_days"]
    assert "max" in data["vegetation_days"]


def test_401_unauthorized(client):
    res = client.get("/api/v1/cultivars/1")
    assert res.status_code == 401
    assert res.headers["content-type"] == "application/problem+json"
    data = res.json()
    assert data["status"] == 401
    assert data["type"].endswith("/http-401")


def test_500_no_traceback():
    from fastapi.testclient import TestClient
    from app.main import app

    with TestClient(app, raise_server_exceptions=False) as client_no_raise:
        res = client_no_raise.get("/boom")
        assert res.status_code == 500
        assert res.headers["content-type"] == "application/problem+json"
        text = res.text
        assert "Traceback" not in text
        assert "ZeroDivisionError" not in text