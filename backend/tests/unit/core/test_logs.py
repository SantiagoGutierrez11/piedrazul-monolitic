"""Formato JSON de los logs que recoge Loki."""
import json
import logging

from app.core.logs import JsonFormatter


def _record(message: str, *args, fields: dict | None = None) -> logging.LogRecord:
    record = logging.LogRecord("piedrazul", logging.INFO, __file__, 1, message, args, None)
    if fields:
        record.fields = fields
    return record


def test_each_log_is_one_json_line_with_its_fields():
    line = JsonFormatter().format(_record("GET %s %s", "/api/v1/citas", 200, fields={"status": 200}))

    entry = json.loads(line)
    assert "\n" not in line
    assert entry["level"] == "INFO"
    assert entry["logger"] == "piedrazul"
    assert entry["message"] == "GET /api/v1/citas 200"
    assert entry["status"] == 200


def test_accents_are_kept_readable():
    line = JsonFormatter().format(_record("Cita cancelada por el médico"))

    assert "médico" in line
