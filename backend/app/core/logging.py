import logging
import os
import json
import re
from logging import Logger, LogRecord
from datetime import datetime

_LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()

def mask_secrets(message: str) -> str:
    """Masks potential secrets in log messages."""
    return re.sub(r"(gsk_[a-zA-Z0-9]+)", "***", message)

class JSONFormatter(logging.Formatter):
    def format(self, record: LogRecord) -> str:
        message = mask_secrets(record.getMessage())
        payload = {
            "timestamp": datetime.utcfromtimestamp(record.created).isoformat() + "Z",
            "level": record.levelname,
            "logger": record.name,
            "message": message,
            "module": record.module,
            "funcName": record.funcName,
            "line": record.lineno,
        }

        if record.exc_info:
            payload["exc_info"] = self.formatException(record.exc_info)

        extras = {
            k: v for k, v in record.__dict__.items()
            if k not in ("name","msg","args","levelname","levelno",
                         "pathname","filename","module","exc_info",
                         "exc_text","stack_info","lineno","funcName",
                         "created","msecs","relativeCreated","thread",
                         "threadName","processName","process")
        }
        if extras:
            payload["extra"] = extras

        return json.dumps(payload, ensure_ascii=False)

# Force JSON logging even if handlers are already present
root = logging.getLogger()
for h in root.handlers[:]:
    root.removeHandler(h)

handler = logging.StreamHandler()
handler.setFormatter(JSONFormatter())
root.addHandler(handler)
root.setLevel(_LOG_LEVEL)

# Also intercept standard Uvicorn loggers
for name in ["uvicorn", "uvicorn.error", "uvicorn.access"]:
    l = logging.getLogger(name)
    l.handlers = []
    l.propagate = True

logger: Logger = logging.getLogger("ragops")
logger.setLevel(_LOG_LEVEL)
