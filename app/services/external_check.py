from typing import Protocol
import httpx


class ExternalCheck(Protocol):
    async def check_code(self, code: str) -> bool:
        ...


class HttpExternalCheck:
    def __init__(self, base_url: str = "https://api.example.org"):
        self.base_url = base_url

    async def check_code(self, code: str) -> bool:
        async with httpx.AsyncClient() as client:
            resp = await client.get(f"{self.base_url}/codes/{code}")
            resp.raise_for_status()
            return resp.json().get("valid", False)


async def get_external_check() -> ExternalCheck:
    return HttpExternalCheck()