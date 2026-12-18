"""Plain-text formatting of Evidence values for the report (fixed en-US / en-IN rules). Port of backend/src/report/format.js."""
from ..util import fixed_loc, fixed_str, is_num, js_round

SYM = {"USD": "$", "INR": "₹", "EUR": "€", "GBP": "£", "JPY": "¥"}
STATUS = {"unavailable": "Data unavailable", "not_meaningful": "Not meaningful", "not_applicable": "Not applicable", "not_comparable": "Not comparable"}


def grp(v, d, cur=None):
    """toLocaleString(en-IN | en-US, {minimumFractionDigits: d, maximumFractionDigits: d})."""
    neg = v < 0 or str(v).startswith("-")     # JS prints a leading minus even for -0 and values that round to zero
    s = fixed_loc(abs(v), d)
    whole, _, frac = s.partition(".")
    if cur == "INR" and len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        whole = ",".join(parts + [tail])
    else:
        whole = f"{int(whole):,}"
    return ("-" if neg else "") + whole + ("." + frac if frac else "")


def money(v, cur):
    a, s = abs(v), "-" if v < 0 else ""
    sym = SYM.get(cur) or (f"{cur} " if cur else "")
    if cur == "INR":
        if a >= 1e12:
            return f"{s}{sym}{fixed_str(a / 1e12, 2)} L Cr"
        if a >= 1e10:
            return f"{s}{sym}{grp(js_round(a / 1e7), 0, 'INR')} Cr"
        if a >= 1e7:
            return f"{s}{sym}{grp(a / 1e7, 2, 'INR')} Cr"
        if a >= 1e5:
            return f"{s}{sym}{fixed_str(a / 1e5, 2)} L"
        return f"{s}{sym}{grp(a, 2, 'INR')}"
    if a >= 1e12:
        return f"{s}{sym}{fixed_str(a / 1e12, 2)}T"
    if a >= 1e9:
        return f"{s}{sym}{fixed_str(a / 1e9, 2)}B"
    if a >= 1e6:
        return f"{s}{sym}{fixed_str(a / 1e6, 2)}M"
    return f"{s}{sym}{grp(a, 2, cur)}"


def count(v, cur):
    if cur == "INR":
        if v >= 1e7:
            return f"{fixed_str(v / 1e7, 2)} Cr"
        if v >= 1e5:
            return f"{fixed_str(v / 1e5, 2)} L"
        return grp(js_round(v), 0, "INR")
    if v >= 1e9:
        return f"{fixed_str(v / 1e9, 2)}B"
    if v >= 1e6:
        return f"{fixed_str(v / 1e6, 2)}M"
    if v >= 1e3:
        return grp(js_round(v), 0)
    return str(js_round(v))


def fmt_evidence(e, price_currency=None):
    if e["status"] != "ok":
        return STATUS.get(e["status"], "Data unavailable")
    v, u = e["value"], e["unit"]
    if u == "currency":
        return money(v, e.get("currency"))
    if u == "percent":
        return f"{'-' if v < 0 else ''}{grp(abs(v), 2)}%"
    if u == "ratio":
        return f"{grp(v, 2)}x"
    if u == "shares":
        return count(v, "INR" if price_currency == "INR" else None)
    if u == "count":
        return grp(v, 0)
    if u == "text":
        return str(v)
    if is_num(v):
        return grp(v, 3 if abs(v) < 10 else 2)
    return str(v)
