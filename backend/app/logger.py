"""Structured JSON-lines logger. Secret-looking fields are redacted; values of keys never appear."""
import json
import sys
from datetime import datetime, UTC

import re

_SECRET = re.compile(r"key|token|secret|authorization|password", re.I)
_sink = {"write": lambda line: (sys.stdout.write(line + "\n"), sys.stdout.flush())}


def _clean(fields):
    out = {}
    for k, v in (fields or {}).items():
        out[k] = "[REDACTED]" if _SECRET.search(k) else (str(v) if isinstance(v, BaseException) else v)
    return out


def _log(level, event, fields):
    ts = datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    _sink["write"](json.dumps({"ts": ts, "level": level, "event": event, **_clean(fields)}, default=str))


def info(event, **fields): _log("info", event, fields)
def warn(event, **fields): _log("warn", event, fields)
def error(event, **fields): _log("error", event, fields)
