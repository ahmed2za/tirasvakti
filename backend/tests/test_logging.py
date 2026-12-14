import json
import logging
import sys

from tirasvakti.logging import JsonFormatter, configure_logging


def test_formatter_writes_one_json_object() -> None:
    try:
        raise ValueError("boom")
    except ValueError:
        record = logging.LogRecord(
            "x", logging.ERROR, __file__, 1, "failed %s", ("job",), sys.exc_info()
        )
    data = json.loads(JsonFormatter().format(record))
    assert data["level"] == "ERROR"
    assert data["logger"] == "x"
    assert data["message"] == "failed job"
    assert "ValueError: boom" in data["exc"]
    assert data["time"].endswith("+00:00")


def test_configure_logging_is_idempotent_and_quiets_uvicorn_access() -> None:
    root = logging.getLogger()
    before = list(root.handlers)
    try:
        configure_logging()
        configure_logging()
        ours = [h for h in root.handlers if isinstance(h.formatter, JsonFormatter)]
        assert len(ours) == 1
        assert logging.getLogger("uvicorn.access").disabled
        assert logging.getLogger("uvicorn.error").propagate
    finally:
        root.handlers = before
