import json
from pathlib import Path

from app.main import app

SPEC_PATH = Path(__file__).resolve().parent.parent / "spec.json"


def test_openapi_spec_matches_saved_snapshot() -> None:
    assert SPEC_PATH.exists(), (
        "Еталон spec.json не знайдено. Запусти вручну: "
        "`uv run python scripts/dump_spec.py` та закоміть файл."
    )

    saved_spec = json.loads(SPEC_PATH.read_text(encoding="utf-8"))
    current_spec = app.openapi()

    assert current_spec == saved_spec, (
        "Виявлено дрейф OpenAPI-специфікації: схема в коді відрізняється від spec.json. "
        "Якщо зміна контракту навмисна — онови файл командою "
        "`uv run python scripts/dump_spec.py`, зафіксуй зміни в журналі/звіті та закоміть spec.json."
    )