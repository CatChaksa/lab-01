import pytest
import httpx

from app.services.external_check import get_external_check
from app.main import app


class SlowExternalCheck:
    async def check_code(self, code: str) -> bool:
        raise httpx.ReadTimeout("шлюз не відповів")


class OkExternalCheck:
    async def check_code(self, code: str) -> bool:
        return True


@pytest.mark.asyncio
async def test_external_timeout_503(client, db, make_auth_headers):
    headers = await make_auth_headers("ext@test.com")

    app.dependency_overrides[get_external_check] = lambda: SlowExternalCheck()
    try:
        res = await client.post(
            "/api/v1/cultivars",
            json={
                "name": "Зовнішній",
                "crop_type": "Пшениця",
                "vegetation_days": 200,
                "registration_number": "EXT00001",
            },
            headers=headers,
        )
        assert res.status_code == 503
        assert "Retry-After" in res.headers
        body = res.json()
        assert body["status"] == 503
        assert body["type"].endswith("/dependency-unavailable")
    finally:
        app.dependency_overrides.pop(get_external_check, None)