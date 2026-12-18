"""Result envelope used by every provider-layer API: {data, status: ok|partial|unavailable, provider, fetchedAt, asOf, reason?, missing?}.
"unavailable" never carries invented data: data is None."""
from datetime import datetime, timezone

from ..util import is_num, iso_now

PROVIDER = "yahoo"


def ok(data, asOf=None, provider=PROVIDER):
    return {"data": data, "status": "ok", "provider": provider, "fetchedAt": iso_now(), "asOf": asOf}


def partial(data, missing, asOf=None, provider=PROVIDER):
    return {"data": data, "status": "partial", "provider": provider, "fetchedAt": iso_now(), "asOf": asOf, "missing": missing}


def unavailable(reason, provider=PROVIDER):
    return {"data": None, "status": "unavailable", "provider": provider, "fetchedAt": iso_now(), "asOf": None, "reason": reason}


def finite(v):
    return v if is_num(v) else None


def metric(value, unit="number", source="yahoo", asOf=None, currency=None, derived=None, note=None):
    m = {"value": finite(value), "unit": unit, "source": source, "asOf": asOf}
    if currency:
        m["currency"] = currency
    if derived:
        m["derived"] = True
        m["source"] = "derived"
        m["formula"] = derived["formula"]
        m["inputs"] = derived["inputs"]
        if derived.get("approximate"):
            m["approximate"] = True
    if note:
        m["note"] = note
    return m


_ = (datetime, timezone)
