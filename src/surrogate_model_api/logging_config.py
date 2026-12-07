import json
import logging
import sys
from datetime import datetime, timezone

LOG_CONTEXT_FIELDS = (
    "request_id",
    "method",
    "path",
    "status_code",
    "duration_ms",
    "run_id",
    "model_id",
    "evaluation_id",
    "mae",
    "rmse",
    "error",
)


class JsonLogFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        log_entry = {
            "timestamp": datetime.fromtimestamp(
                record.created,
                tz=timezone.utc,
            ).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        for field in LOG_CONTEXT_FIELDS:
            value = getattr(record, field, None)
            if value is not None:
                log_entry[field] = value
        if record.exc_info:
            log_entry["exception"] = self.formatException(record.exc_info)
        return json.dumps(log_entry, ensure_ascii=False)


def configure_logging() -> None:
    application_logger = logging.getLogger("surrogate_model_api")
    if not any(
        handler.name == "surrogate_model_api_json"
        for handler in application_logger.handlers
    ):
        handler = logging.StreamHandler(sys.stdout)
        handler.name = "surrogate_model_api_json"
        handler.setFormatter(JsonLogFormatter())
        application_logger.addHandler(handler)
    application_logger.setLevel(logging.INFO)
    application_logger.propagate = False
