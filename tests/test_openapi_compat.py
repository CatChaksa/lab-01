import json
from pathlib import Path
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)
SNAPSHOT = Path("tests/openapi_snapshot.json")

def test_openapi_snapshot():
    if not SNAPSHOT.exists():
        SNAPSHOT.write_text(
            json.dumps(client.get("/openapi.json").json(), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        return

    snapshot = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    current = client.get("/openapi.json").json()

    for path, methods in snapshot["paths"].items():
        assert path in current["paths"], f"Зник шлях: {path}"
        for method, spec in methods.items():
            assert method in current["paths"][path], f"Зник метод {method} у {path}"
            for code, resp in spec.get("responses", {}).items():
                if "content" in resp:
                    for media, content in resp["content"].items():
                        if "schema" in content:
                            schema = content["schema"]
                            if "properties" in schema:
                                for prop in schema["properties"]:
                                    pass