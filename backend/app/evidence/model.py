"""Evidence model. Every number or fact the scorecard and narrative may use is an Evidence item.
A missing value is ALWAYS status "unavailable" with value None - never 0. IDs are stable ("valuation.pe_ttm")."""
import math

CATEGORIES = ["profile", "quote", "valuation", "profitability", "growth", "leverage", "liquidity", "cashflow", "dividends", "ownership", "momentum", "peers", "news"]
STATUSES = ["ok", "unavailable", "not_meaningful", "not_applicable", "not_comparable"]


def is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def is_missing(v):
    return v is None or (isinstance(v, float) and not math.isfinite(v)) or (isinstance(v, str) and v.strip() == "")


def make_evidence(id, category, label, value, o=None):
    o = o or {}
    if category not in CATEGORIES:
        raise ValueError(f"unknown evidence category {category}")
    status = o.get("status") or ("unavailable" if is_missing(value) else "ok")
    if status not in STATUSES:
        raise ValueError(f"unknown evidence status {status}")
    unit = o.get("unit") or "number"
    e = {
        "id": id, "category": category, "label": label,
        "value": (None if is_missing(value) else value) if status == "ok" else None,
        "unit": unit,
        "currency": (o.get("currency") or None) if o.get("unit") == "currency" else None,
        "source": o.get("source") or "yahoo",
        "sourceUrl": o.get("sourceUrl") or None,
        "fetchedAt": o.get("fetchedAt") or None,
        "asOf": o.get("asOf") or None,
        "status": status,
        "derived": bool(o.get("derived")),
    }
    if status != "ok":
        e["reason"] = o.get("reason") or ("Not provided by Yahoo Finance" if status == "unavailable" else status)
    if o.get("derived"):
        e["formula"] = o.get("formula")
        e["inputs"] = o.get("inputs") or {}
        if o.get("approximate"):
            e["approximate"] = True
    if o.get("note"):
        e["note"] = o["note"]
    if o.get("thirdParty"):
        e["thirdParty"] = True
    if status == "not_meaningful" and not is_missing(o.get("rawValue")):
        e["rawValue"] = o["rawValue"]
    return e


def section_status(items):
    applicable = [i for i in items if i["status"] != "not_applicable"]
    have = [i for i in applicable if i["status"] in ("ok", "not_meaningful")]
    status = "unavailable" if not applicable else "ok" if len(have) == len(applicable) else "unavailable" if not have else "partial"
    return {"status": status, "available": len(have), "applicable": len(applicable),
            "unavailable": [i["id"] for i in applicable if i not in have]}


def summarize(items):
    sections = {}
    for c in CATEGORIES:
        part = [i for i in items if i["category"] == c]
        if part:
            sections[c] = {**section_status(part), "total": len(part)}
    return sections
