"""Normalized errors and the HTTP error envelope (identical to backend/src/lib/errors.js)."""
from __future__ import annotations

import re

from fastapi.responses import JSONResponse


class ProviderError(Exception):
    """code: NOT_FOUND | RATE_LIMITED | TIMEOUT | UPSTREAM | CIRCUIT_OPEN | BAD_REQUEST | AUTH_SESSION"""

    def __init__(self, code: str, message: str = "", **extra):
        super().__init__(message)
        self.code = code
        self.message = message
        for k, v in extra.items():
            setattr(self, k, v)


NOT_FOUND_RE = re.compile(r"not found|no fundamentals data|no data found|delisted|invalid symbol|symbol may be delisted|no chart data|no timezone found|404", re.I)
RATE_RE = re.compile(r"too many requests|429|rate.?limit", re.I)
AUTH_RE = re.compile(r"crumb|set-cookie|cookie|\b401\b|unauthorized|invalid cookie", re.I)
NET_RE = re.compile(r"ECONNRESET|ETIMEDOUT|ENOTFOUND|EAI_AGAIN|fetch failed|socket hang up|network|\b5\d\d\b|timeout|timed out|connection", re.I)

HTTP = {"INTERNAL": 500, "NOT_FOUND": 404, "BAD_REQUEST": 400, "RATE_LIMITED": 429, "TIMEOUT": 504,
        "CIRCUIT_OPEN": 503, "UPSTREAM": 502, "AUTH_SESSION": 502}
PUBLIC_CODE = {"NOT_FOUND": "SYMBOL_NOT_FOUND"}


def classify(err) -> str:
    if isinstance(err, ProviderError):
        return err.code
    m = str(err)
    if getattr(err, "code", None) == "BAD_RANGE":
        return "BAD_REQUEST"
    if NOT_FOUND_RE.search(m):
        return "NOT_FOUND"
    if RATE_RE.search(m):
        return "RATE_LIMITED"
    if AUTH_RE.search(m):
        return "AUTH_SESSION"
    if NET_RE.search(m):
        return "UPSTREAM"
    return "INTERNAL"


def error_body(err, symbol: str | None = None) -> tuple[int, dict]:
    c = classify(err)
    status = getattr(err, "http_status", None) or HTTP.get(c, 500)
    msg = str(err) if not isinstance(err, ProviderError) else err.message
    body = {
        "success": False,
        "code": PUBLIC_CODE.get(c, c),
        "message": f"No data found{' for ' + symbol if symbol else ''}" if c == "NOT_FOUND"
        else "Internal error" if c == "INTERNAL" else "Market data provider error" if status >= 500 else msg,
    }
    if symbol:
        body["symbol"] = symbol
    if c in ("RATE_LIMITED", "CIRCUIT_OPEN") or getattr(err, "blocked", False):
        body["status"] = "unavailable"
        body["code"] = "CIRCUIT_OPEN" if c == "CIRCUIT_OPEN" else "RATE_LIMITED"
        body["reason"] = "Market data is temporarily unavailable: the data provider is rate-limiting this server. Please retry in a minute."
        body["message"] = body["reason"]
    return status, body


def send_error(err, symbol: str | None = None) -> JSONResponse:
    status, body = error_body(err, symbol)
    return JSONResponse(body, status_code=status)


class ApiError(Exception):
    """An error with an explicit HTTP status and envelope (e.g. BAD_REQUEST, BAD_SYMBOL)."""

    def __init__(self, status: int, code: str, message: str, **extra):
        self.status, self.code, self.message, self.extra = status, code, message, extra

    def response(self) -> JSONResponse:
        return JSONResponse({"success": False, "code": self.code, "message": self.message, **self.extra}, status_code=self.status)
