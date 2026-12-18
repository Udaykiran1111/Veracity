"""Number grounding: every number in a claim must exist (within display rounding) in the evidence the claim cites."""
import re

from ..util import is_num

MULT = [
    (re.compile(r"^lakh\s*crores?$|^l\s*cr$", re.I), 1e12), (re.compile(r"^crores?$|^cr$", re.I), 1e7), (re.compile(r"^lakhs?$", re.I), 1e5),
    (re.compile(r"^(trillion|tn|t)$", re.I), 1e12), (re.compile(r"^(billion|bn|b)$", re.I), 1e9), (re.compile(r"^(million|mn|m)$", re.I), 1e6),
    (re.compile(r"^(thousand|k)$", re.I), 1e3),
]
RE = re.compile(
    r"(?<![\w.])(?:[$€£₹]\s?|USD\s?|INR\s?|Rs\.?\s?)?[-−–]?\s?(\d[\d,]*(?:\.\d+)?)\s?"
    r"(%|percent|per cent|×|x\b|lakh\s*crores?|l\s*cr\b|crores?\b|cr\b|lakhs?\b|trillion\b|billion\b|million\b|thousand\b|tn\b|bn\b|mn\b|t\b|b\b|m\b|k\b)?",
    re.I | re.A)
PCT = re.compile(r"%|percent|per cent", re.I)


def extract_numbers(text):
    out = []
    for m in RE.finditer(str(text)):
        raw = m.group(1).replace(",", "")
        try:
            n = float(raw)
        except ValueError:
            continue
        suffix = (m.group(2) or "").strip()
        mult = 1
        if suffix:
            mult = next((mv for rx, mv in MULT if rx.search(suffix)), 1)
        decimals = len(raw.split(".")[1]) if "." in raw else 0
        out.append({"token": m.group(0).strip(), "n": n, "mult": mult, "decimals": decimals, "value": n * mult,
                    "tol": 0.5 * 10 ** (-decimals) * mult + 1e-9, "percent": bool(PCT.search(suffix))})
    return out


def candidates_of(e):
    c = []

    def push(v):
        if is_num(v):
            c.append(abs(v))
    label_only = e["status"] != "ok"
    if not label_only:
        push(e.get("value"))
        push(e.get("rawValue"))
        for v in (e.get("inputs") or {}).values():
            push(v)
    text = " ".join(t for t in [e.get("label"), e["value"] if not label_only and isinstance(e.get("value"), str) else ""] if t)
    for m in re.finditer(r"\d+(?:\.\d+)?", text):
        push(float(m.group(0)))
    for x in extract_numbers(text):
        push(x["value"])
    yr = None if label_only else re.search(r"\b(19|20)\d\d\b", str(e.get("asOf") or ""), re.A)
    if yr:
        push(float(yr.group(0)))
    return c


def unsupported_numbers(text, cited):
    cands = [c for e in cited for c in candidates_of(e)]
    return [x["token"] for x in extract_numbers(text)
            if not any(abs(x["value"] - c) <= x["tol"] or (x["mult"] == 1 and abs(x["n"] - c) <= x["tol"]) for c in cands)]
