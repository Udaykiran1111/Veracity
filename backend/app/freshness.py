"""Turns a raw market quote into an honest freshness description. Follows Yahoo's own flag (exchangeDataDelayedBy) conservatively:
only delay == 0 is called "Live"; any positive/unknown delay is "Delayed". Closed markets are "Closed". Port of services/freshness.js."""
import math
import time

from .util import is_num, iso_ms, js_round, parse_ms

STATE = {"REGULAR": "open", "PRE": "pre", "PREPRE": "closed", "POST": "post", "POSTPOST": "closed", "CLOSED": "closed"}
STALE_AFTER_SEC = 300


def describe(q, now_ms=None):
    now_ms = time.time() * 1000 if now_ms is None else now_ms
    state = STATE.get(q.get("marketState"), "unknown")
    delay = q.get("delayMinutes") if is_num(q.get("delayMinutes")) else None
    freshness = "closed" if state == "closed" else "unknown" if state == "unknown" else ("live" if delay == 0 else "delayed")
    qms = parse_ms(q["quoteTime"]) if q.get("quoteTime") else None
    age = max(0, js_round((now_ms - qms) / 1000)) if qms is not None and not math.isnan(qms) else None
    stale = state in ("open", "pre", "post") and age is not None and age > STALE_AFTER_SEC
    session = "Pre-market" if state == "pre" else "After-hours" if state == "post" else None
    if freshness == "closed":
        label = "Closed"
    elif freshness == "live":
        label = f"{session} · Live" if session else "Live"
    elif freshness == "delayed":
        label = f"{session + ' · ' if session else ''}Delayed{f' ({delay} min)' if delay else ''}"
    else:
        label = "Status unknown"
    return {"state": state, "freshness": freshness, "delayMinutes": delay, "label": label, "ageSec": age, "stale": stale}


def poll_interval_ms(view):
    if view["freshness"] == "closed":
        return 300_000
    if view["state"] in ("pre", "post"):
        return 30_000
    if view["state"] == "open":
        return 5_000 if view.get("delayMinutes") == 0 else 10_000
    return 15_000


def to_view(q, fetched_at_ms=None, now_ms=None):
    d = describe(q, now_ms)
    fa = iso_ms(time.time() * 1000 if fetched_at_ms is None else fetched_at_ms)
    return {
        "symbol": q["symbol"], "name": q["name"], "currency": q["currency"], "exchange": q["exchange"], "quoteType": q["quoteType"],
        "price": q["price"], "change": q["change"], "changePercent": q["changePercent"], "volume": q["volume"],
        "previousClose": q["previousClose"], "open": q["open"], "dayHigh": q["dayHigh"], "dayLow": q["dayLow"],
        "yearHigh": q["yearHigh"], "yearLow": q["yearLow"], "marketCap": q["marketCap"], "pe": q["pe"], "eps": q["eps"],
        "marketState": q["marketState"], "state": d["state"], "freshness": d["freshness"], "delayMinutes": d["delayMinutes"],
        "label": d["label"], "quoteTime": q["quoteTime"], "timezone": q.get("timezone"), "timezoneShort": q.get("timezoneShort"), "ageSec": d["ageSec"], "stale": d["stale"],
        "fetchedAt": fa, "source": "Yahoo Finance",
    }
