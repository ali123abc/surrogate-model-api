import json
import logging

from surrogate_model_api.logging_config import JsonLogFormatter


def test_json_log_formatter_includes_request_context() -> None:
    record = logging.LogRecord(
        name="surrogate_model_api",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="HTTP request completed",
        args=(),
        exc_info=None,
    )
    record.request_id = "request-123"
    record.status_code = 200

    formatted = json.loads(JsonLogFormatter().format(record))

    assert formatted["message"] == "HTTP request completed"
    assert formatted["request_id"] == "request-123"
    assert formatted["status_code"] == 200
