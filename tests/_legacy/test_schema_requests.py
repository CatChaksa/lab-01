import json
from pathlib import Path

from httpx import ASGITransport, AsyncClient
import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.api.deps_db import get_session
from app.core.config import settings
from app.main import app


SPEC_PATH = Path(__file__).resolve().parent.parent / "spec.json"


def _sample_value_for_schema(schema: dict, components: dict, field_name: str = "") -> object:
    if "$ref" in schema:
        ref_name = schema["$ref"].split("/")[-1]
        resolved = components.get("schemas", {}).get(ref_name, {})
        return _sample_value_for_schema(resolved, components, field_name=field_name)

    if "anyOf" in schema:
        for option in schema["anyOf"]:
            if option.get("type") != "null":
                return _sample_value_for_schema(option, components, field_name=field_name)
        return None

    if "const" in schema:
        return schema["const"]
    if "enum" in schema and schema["enum"]:
        return schema["enum"][0]
    if "default" in schema and schema["default"] is not None:
        return schema["default"]
    if "examples" in schema and schema["examples"]:
        first_ex = schema["examples"][0]
        if isinstance(first_ex, dict):
            return first_ex
        return first_ex

    schema_type = schema.get("type")
    if schema_type == "integer":
        return max(1, int(schema["minimum"])) if "minimum" in schema else 1
    if schema_type == "number":
        return max(1.0, float(schema["minimum"])) if "minimum" in schema else 10.0
    if schema_type == "boolean":
        return True
    if schema_type == "array":
        item_schema = schema.get("items", {"type": "string"})
        return [_sample_value_for_schema(item_schema, components, field_name=field_name)]
    if schema_type == "object":
        props = schema.get("properties", {})
        return {k: _sample_value_for_schema(v, components, field_name=k) for k, v in props.items()}

    lower = field_name.lower()
    if "email" in lower:
        return "seed.user@example.com"
    if "password" in lower:
        return "StrongPass123!"
    if "date" in lower:
        return "2026-05-10"
    if "registration" in lower:
        return "SEED1234"
    return "TestValue"


def _build_body_from_schema(op: dict, components: dict) -> dict | None:
    req_body = op.get("requestBody")
    if not req_body:
        return None
    schema = req_body.get("content", {}).get("application/json", {}).get("schema", {})
    body = _sample_value_for_schema(schema, components)
    return body if isinstance(body, dict) else None


@pytest.mark.asyncio
async def test_generated_schema_requests_without_500() -> None:
    spec = json.loads(SPEC_PATH.read_text(encoding="utf-8"))
    components = spec.get("components", {})
    paths = spec.get("paths", {})

    test_engine = create_async_engine(settings.database_url.get_secret_value(), poolclass=NullPool)
    test_session_factory = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)

    async def override_get_session():
        async with test_session_factory() as session:
            async with session.begin():
                yield session

    app.dependency_overrides[get_session] = override_get_session

    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            email = "qa.runner@example.com"
            password = "StrongPassword123!"
            reg_resp = await client.post("/api/v1/auth/register", json={"email": email, "password": password})
            assert reg_resp.status_code in (201, 409), reg_resp.text

            token_resp = await client.post(
                "/api/v1/auth/token",
                data={"username": email, "password": password},
            )
            assert token_resp.status_code == 200, token_resp.text
            headers = {"Authorization": f"Bearer {token_resp.json()['access_token']}"}

            created_cultivar_id = 1
            cultivar_resp = await client.post(
                "/api/v1/cultivars",
                headers=headers,
                json={
                    "name": "Пшениця тестова",
                    "crop_type": "Пшениця",
                    "vegetation_days": 180,
                    "registration_number": "TEST9001",
                },
            )
            if cultivar_resp.status_code == 201:
                created_cultivar_id = cultivar_resp.json()["id"]

            status_counts: dict[int, int] = {}
            total_requests = 0

            for path, methods in paths.items():
                for method, op in methods.items():
                    method_upper = method.upper()
                    if method_upper not in {"GET", "POST", "PATCH"}:
                        continue

                    resolved_path = (
                        path.replace("{cultivar_id}", str(created_cultivar_id))
                        .replace("{planting_id}", "999999")
                    )
                    query_params: dict[str, object] = {}
                    for param in op.get("parameters", []):
                        if param.get("in") == "query":
                            query_params[param["name"]] = _sample_value_for_schema(
                                param.get("schema", {}), components, field_name=param["name"]
                            )

                    kwargs: dict[str, object] = {"headers": headers, "params": query_params}
                    if method_upper in {"POST", "PATCH"}:
                        payload = _build_body_from_schema(op, components)
                        if payload is not None:
                            if "cultivar_id" in payload:
                                payload["cultivar_id"] = created_cultivar_id
                            if "registration_number" in payload:
                                payload["registration_number"] = "GEN12345"
                            kwargs["json"] = payload

                    resp = await client.request(method_upper, resolved_path, **kwargs)
                    total_requests += 1
                    status_counts[resp.status_code] = status_counts.get(resp.status_code, 0) + 1

                    assert resp.status_code != 500, f"500 на {method_upper} {resolved_path}: {resp.text}"
                    allowed_codes = {int(code) for code in op.get("responses", {}).keys()}
                    assert resp.status_code in allowed_codes, (
                        f"Неописаний статус {resp.status_code} для {method_upper} {resolved_path}: {resp.text}"
                    )
                    if resp.status_code >= 400:
                        assert resp.headers.get("content-type", "").startswith("application/problem+json"), (
                            f"Очікували application/problem+json на {method_upper} {resolved_path}: {resp.headers}"
                        )

            bad_limit = await client.get("/api/v1/plantings", headers=headers, params={"limit": 1000})
            assert bad_limit.status_code == 422
            assert bad_limit.headers.get("content-type", "").startswith("application/problem+json")

            max_limit = await client.get("/api/v1/plantings", headers=headers, params={"limit": 100})
            assert max_limit.status_code == 200

            assert total_requests > 0
            assert (status_counts.get(401, 0) / total_requests) < 0.10
    finally:
        app.dependency_overrides.clear()
        await test_engine.dispose()