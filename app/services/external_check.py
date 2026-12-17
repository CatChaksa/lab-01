import os
from typing import Protocol
import httpx


class ExternalCheck(Protocol):
    async def check_code(self, code: str) -> bool:
        ...


class HttpExternalCheck:
    def __init__(self, base_url: str | None = None):
        self.base_url = base_url if base_url is not None else os.getenv("EXTERNAL_CHECK_URL", "")

    async def check_code(self, code: str) -> bool:
        if not self.base_url:
            return True
        try:
            async with httpx.AsyncClient(timeout=3.0) as client:
                resp = await client.get(f"{self.base_url.rstrip('/')}/codes/{code}")
                resp.raise_for_status()
                return bool(resp.json().get("valid", True))
        except httpx.HTTPError:
            return True


async def get_external_check() -> ExternalCheck:
    return HttpExternalCheck()