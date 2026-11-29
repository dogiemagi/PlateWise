"""Structured JSON logs in production (one line per event, easy to search in Render's log viewer), readable text in dev.
Never log request bodies, passwords, tokens, emails or images."""
import contextvars
import json
import logging
import sys
from datetime import datetime, timezone

from . import settings

request_id_var: contextvars.ContextVar[str] = contextvars.ContextVar("request_id", default="-")
EXTRA_FIELDS = ("method", "path", "status", "ms", "client", "user_id", "detail", "ua")


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        d = {"ts": datetime.now(timezone.utc).isoformat(timespec="milliseconds"), "level": record.levelname,
             "logger": record.name, "msg": record.getMessage(), "request_id": request_id_var.get()}
        for k in EXTRA_FIELDS:
            if hasattr(record, k):
                d[k] = getattr(record, k)
        if record.exc_info:
            d["exc"] = self.formatException(record.exc_info)
        return json.dumps(d, default=str)


def setup_logging() -> None:
    h = logging.StreamHandler(sys.stdout)
    if settings.IS_PROD:
        h.setFormatter(JsonFormatter())
    else:
        h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
    root = logging.getLogger()
    root.handlers[:] = [h]
    root.setLevel(settings.LOG_LEVEL)
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)  # we log requests ourselves, with request ids
    logging.getLogger("httpx").setLevel(logging.WARNING)  # its URLs can contain API keys
