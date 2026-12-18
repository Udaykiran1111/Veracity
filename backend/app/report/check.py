"""Verifies that every number printed in a report exists in the evidence / scorecard it was rendered from."""
import re

from ..narrative.numbers import extract_numbers
from ..scorecard.scorecard import DEFAULT_RULES as RULES
from ..util import is_num, js_round


def pool(result):
    c = []

    def push(v):
        if is_num(v):
            c.append(abs(v))

    def digits(s):
        for m in re.finditer(r"\d+(?:\.\d+)?", "" if s is None else str(s)):
            push(float(m.group(0)))
    for e in result["evidence"]["items"]:
        push(e.get("value"))
        push(e.get("rawValue"))
        for v in (e.get("inputs") or {}).values():
            push(v)
        digits(e.get("label"))
        if isinstance(e.get("value"), str):
            digits(e["value"])
            for x in extract_numbers(e["value"]):
                push(x["value"])
        for k in ("asOf", "fetchedAt", "formula", "reason", "note"):
            digits(e.get(k))
    sc = result["scorecard"]
    for v in (sc["score"], sc["confidence"]["value"], sc["confidence"]["completeness"], sc["confidence"]["agreement"]):
        push(v)
    for v in sc["categories"].values():
        push(v["score"])
        push(v["weight"])
        push(js_round(v["weight"] * 100))
    for r in sc["rules"]:
        push(r["value"])
        push(r["signal"])
        digits(r["id"])
        digits(r["label"])
        digits(r.get("reason"))
    for v in (RULES["verdict"]["buyAtLeast"], RULES["verdict"]["avoidAtMost"], 0, 1):
        push(v)
    digits(sc["version"])
    digits(result["generatedAt"])
    digits(result["symbol"])
    for s in list(sc.get("caveats") or []) + list(sc.get("notes") or []):
        digits(s)
    for cl in result["narrative"].get("claims") or []:
        digits(cl["text"])
    return c


def unsupported(text, result):
    cands = pool(result)
    bad = []
    for line in text.split("\n"):
        clean = re.sub(r"https?://\S+", " ", line)
        clean = re.sub(r"\b[a-z]+\.[a-z0-9_]+\b", " ", clean)
        clean = re.sub(r"^\s*(?:[-*]|\d+\.)\s+", " ", clean, count=1)
        clean = re.sub(r"^#+\s*\d+\.\s*", " ", clean, count=1)
        clean = re.sub(r"&[a-z]+;", " ", clean)
        for x in extract_numbers(clean):
            if not any(abs(x["value"] - c) <= x["tol"] + 1e-9 or (x["mult"] == 1 and abs(x["n"] - c) <= x["tol"] + 1e-9) for c in cands):
                bad.append({"token": x["token"], "line": line[:120]})
    return bad
