"""Structured JSON logging setup.

Deliberately hand-rolled instead of pulling in a logging-formatter
dependency: it's about twenty lines and keeping the dependency surface
small matters for a service whose whole pitch is "runs cleanly offline
with nothing extra required".
"""

from __future__ import annotations

import json
import logging
import sys
import time

from app.config import get_settings

_RESERVED = set(logging.LogRecord(
    name="", level=0, pathname="", lineno=0, msg="", args=(), exc_info=None
).__dict__.keys())


class JsonFormatter(logging.Formatter):
    """Formats each log record as a single line of JSON."""

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(record.created)),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        extras = {k: v for k, v in record.__dict__.items() if k not in _RESERVED}
        payload.update(extras)
        if record.exc_info:
            payload["exc_info"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def configure_logging() -> None:
    """Idempotently configure the root logger to emit JSON to stdout."""
    root = logging.getLogger()
    already_configured = any(
        isinstance(h, logging.StreamHandler) and getattr(h, "_copilot_json", False)
        for h in root.handlers
    )
    if already_configured:
        return
    settings = get_settings()
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    handler._copilot_json = True  # type: ignore[attr-defined]
    root.handlers = [handler]
    root.setLevel(settings.log_level)
