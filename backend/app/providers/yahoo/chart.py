"""Chart range planning + normalization. Pure functions; the network call lives in the provider. A missing price is dropped, never 0."""
from datetime import datetime, timedelta, UTC
from zoneinfo import ZoneInfo

from ...util import iso_ms
from .mappers import num, to_iso

DAY = 24 * 3600 * 1000
RANGES = {
    "1D": {"interval": "5m", "lookbackDays": 5, "sessions": 1}, "5D": {"interval": "15m", "lookbackDays": 9, "sessions": 5},
    "1M": {"interval": "1d", "lookbackDays": 31}, "6M": {"interval": "1d", "lookbackDays": 183}, "YTD": {"interval": "1d", "ytd": True},
    "1Y": {"interval": "1d", "lookbackDays": 366}, "5Y": {"interval": "1wk", "lookbackDays": 366 * 5}, "MAX": {"interval": "1mo", "max": True},
}


def plan_range(key, now=None):
    spec = RANGES.get(str(key or "").upper())
    if not spec:
        return None
    now = now or datetime.now(UTC)
    if spec.get("ytd"):
        period1 = datetime(now.year, 1, 1, tzinfo=UTC)
    elif spec.get("max"):
        period1 = datetime(1970, 1, 2, tzinfo=UTC)
    else:
        period1 = now - timedelta(days=spec["lookbackDays"])
    return {"key": key.upper(), "interval": spec["interval"], "period1": period1, "period2": now, "sessions": spec.get("sessions") or None}


def session_date(iso, tz):
    """Local calendar date (YYYY-MM-DD) of an ISO timestamp in the exchange time zone."""
    dt = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    try:
        return dt.astimezone(ZoneInfo(tz or "UTC")).date().isoformat()
    except Exception:
        return dt.date().isoformat()


def normalize_chart(quotes, meta, plan):
    bars = []
    for q in quotes or []:
        if q and q.get("date") is not None and num(q.get("close")) is not None:
            bars.append({"t": to_iso(q["date"]), "o": num(q.get("open")), "h": num(q.get("high")), "l": num(q.get("low")), "c": q["close"], "v": num(q.get("volume"))})
    if plan["sessions"]:
        tz = (meta or {}).get("exchangeTimezoneName")
        dates = sorted({session_date(b["t"], tz) for b in bars})
        keep = set(dates[-plan["sessions"]:])
        bars = [b for b in bars if session_date(b["t"], tz) in keep]
    return {"interval": plan["interval"], "currency": (meta or {}).get("currency") or None, "timezone": (meta or {}).get("exchangeTimezoneName") or None,
            "previousClose": None, "points": bars}


_ = iso_ms
