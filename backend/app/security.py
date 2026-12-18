"""Security headers, CORS allow-list, per-IP rate limits and symbol validation (ASGI, so SSE streams are never buffered).
Order: headers -> CORS -> body size -> /healthz (never rate limited) -> global limit -> per-route limit."""
from __future__ import annotations

import json
import re
import time

SYMBOL_RE = re.compile(r"^[A-Za-z0-9^][A-Za-z0-9.\-=^&]{0,14}$")   # & is needed for M&M.NS


def is_valid_symbol(s) -> bool:
    return isinstance(s, str) and bool(SYMBOL_RE.match(s)) and "\n" not in s


def parse_symbols(raw, max_symbols: int = 25) -> dict:
    items = [s.strip() for s in str(raw or "").split(",") if s.strip()]
    if not items:
        return {"error": "symbols is required"}
    if len(items) > max_symbols:
        return {"error": f"At most {max_symbols} symbols per request"}
    bad = next((s for s in items if not is_valid_symbol(s)), None)
    if bad:
        return {"error": f'Invalid symbol "{bad[:20]}"'}
    seen, out = set(), []
    for s in items:
        u = s.upper()
        if u not in seen:
            seen.add(u)
            out.append(u)
    return {"symbols": out}


class RateLimiter:
    """Fixed-window per-key counter."""

    def __init__(self, window_ms=60_000, max=120, name="default", now=None):
        self.window_ms, self.max, self.name = window_ms, max, name
        self.now = now or (lambda: time.time() * 1000)
        self.hits: dict = {}

    def check(self, key):
        """Returns (allowed, remaining, retry_after_seconds)."""
        t = self.now()
        e = self.hits.get(key)
        if e is None or t >= e["reset"]:
            e = {"count": 0, "reset": t + self.window_ms}
            self.hits[key] = e
        e["count"] += 1
        if len(self.hits) > 10_000:
            for k in [k for k, v in self.hits.items() if t >= v["reset"]]:
                del self.hits[k]
        remaining = max(0, self.max - e["count"])
        if e["count"] > self.max:
            return False, remaining, -(-int(e["reset"] - t) // 1000) or 1
        return True, remaining, 0


def json_response_start(status, headers):
    return {"type": "http.response.start", "status": status, "headers": headers}


async def _send_json(send, status, body, extra_headers=()):
    data = json.dumps(body, separators=(",", ":")).encode()
    await send({"type": "http.response.start", "status": status, "headers": [
        (b"content-type", b"application/json; charset=utf-8"), (b"content-length", str(len(data)).encode()), *extra_headers]})
    await send({"type": "http.response.body", "body": data})


class Guard:
    """Pure-ASGI middleware. rate_limits: {"global": n, "stocks": n, ...} overrides defaults (used by tests)."""

    PREFIX_LIMITS = [("/api/stocks", "stocks", 300), ("/api/company", "company", 240), ("/api/research", "research", 10),
                     ("/api/report", "report", 10), ("/api/market", "market", 240)]

    def __init__(self, app, cors_origins, rate_limits: dict | None = None, now=None, max_body=20 * 1024):
        self.app, self.allowed, self.max_body = app, list(cors_origins), max_body
        rl = rate_limits or {}
        self.global_limiter = RateLimiter(60_000, rl.get("global", 600), "global", now)
        self.limiters = [(p, RateLimiter(60_000, rl.get(n, d), n, now)) for p, n, d in self.PREFIX_LIMITS]

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        headers = {k.decode().lower(): v.decode("latin-1") for k, v in scope["headers"]}
        origin = headers.get("origin")
        path = scope["path"]
        base = [(b"x-content-type-options", b"nosniff"), (b"x-frame-options", b"DENY"), (b"referrer-policy", b"no-referrer"),
                (b"cross-origin-resource-policy", b"same-site")]
        cors = []
        if origin:
            if origin not in self.allowed:
                return await _send_json(send, 403, {"success": False, "code": "CORS_FORBIDDEN", "message": "Origin not allowed"}, base)
            cors = [(b"access-control-allow-origin", origin.encode()), (b"vary", b"Origin"),
                    (b"access-control-allow-methods", b"GET,POST,OPTIONS"), (b"access-control-allow-headers", b"Content-Type")]
            if scope["method"] == "OPTIONS":
                await send({"type": "http.response.start", "status": 204, "headers": base + cors})
                return await send({"type": "http.response.body", "body": b""})
        extra = base + cors

        async def send2(msg):
            if msg["type"] == "http.response.start":
                have = {k.lower() for k, _ in msg["headers"]}
                msg = {**msg, "headers": list(msg["headers"]) + [h for h in extra if h[0] not in have]}
            await send(msg)

        if int(headers.get("content-length") or 0) > self.max_body:
            return await _send_json(send2, 413, {"success": False, "code": "PAYLOAD_TOO_LARGE", "message": "Request body too large"})
        if path != "/healthz":
            ip = (scope.get("client") or ("unknown", 0))[0]
            limiters = [self.global_limiter] + [lim for p, lim in self.limiters if path == p or path.startswith(p + "/")]
            for lim in limiters:
                ok, remaining, retry = lim.check(ip)
                if not ok:
                    return await _send_json(send2, 429, {"success": False, "code": "RATE_LIMITED",
                                                          "message": f"Too many requests ({lim.name}). Retry in {retry}s.", "retryAfter": retry},
                                            [(b"retry-after", str(retry).encode()), (b"x-ratelimit-limit", str(lim.max).encode()), (b"x-ratelimit-remaining", b"0")])
        await self.app(scope, receive, send2)
