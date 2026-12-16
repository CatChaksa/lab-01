import json

import structlog

from app.core.logging import configure_logging


def test_censor_hides_password_and_nested_payload(capsys):
    configure_logging("INFO")
    log = structlog.get_logger()

    log.info(
        "auth_request",
        username="seed_specialist",
        password="secret123",
        payload={"password": "secret123", "nested": {"refresh_token": "secret123"}},
    )

    out = capsys.readouterr().out
    json_lines = [line for line in out.splitlines() if line.strip().startswith("{")]
    assert json_lines, "Очікувався хоча б один JSON-рядок у stdout"

    record = json.loads(json_lines[-1])
    raw_record = json.dumps(record, ensure_ascii=False)

    assert "secret123" not in raw_record
    assert record["password"] == "***"
    assert record["payload"]["password"] == "***"
    assert record["payload"]["nested"]["refresh_token"] == "***"