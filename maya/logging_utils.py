"""maya/logging_utils.py — Lightweight structured logging for M.A.Y.A.

Supports plain text (default) or JSON lines controlled via environment variables:
  MAYA_LOG_LEVEL   = DEBUG | INFO | WARNING | ERROR  (default: INFO)
  MAYA_LOG_FORMAT  = text | json                     (default: text)
"""
from __future__ import annotations

import json
import logging
import os
import sys
from datetime import datetime, timezone


class _JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)


def get_logger(name: str) -> logging.Logger:
    """Return a configured logger instance without duplicating handlers."""
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        fmt = os.getenv("MAYA_LOG_FORMAT", "text").strip().lower()
        if fmt == "json":
            handler.setFormatter(_JsonFormatter())
        else:
            handler.setFormatter(
                logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
            )
        logger.addHandler(handler)
        level_name = os.getenv("MAYA_LOG_LEVEL", "INFO").strip().upper()
        logger.setLevel(getattr(logging, level_name, logging.INFO))
        logger.propagate = False
    return logger
