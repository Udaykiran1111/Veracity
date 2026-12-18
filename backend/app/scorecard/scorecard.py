"""Rule-based scorecard. Deterministic, table-driven, no LLM, no I/O. Port of backend/src/scorecard/scorecard.js."""
import json
from pathlib import Path

from ..evidence.model import is_num
from ..util import js_round, r2, seq_sum

DEFAULT_RULES = json.loads((Path(__file__).resolve().parent.parent / "data" / "rules.config.json").read_text("utf-8"))


def signal_for(rule, v):
    d, pos, neg = rule["direction"], rule["positive"], rule["negative"]
    if d == "higher_is_better":
        if pos is not None and v >= pos:
            return 1
        if neg is not None and v < neg:
            return -1
        return 0
    if d == "lower_is_better":
        if pos is not None and v <= pos:
            return 1
        if neg is not None and v > neg:
            return -1
        return 0
    raise ValueError(f"rule {rule['id']}: unknown direction {d}")


def evaluate(evidence, cfg=None):
    cfg = cfg or DEFAULT_RULES
    by_id = {i["id"]: i for i in evidence["items"]}
    cat_w = cfg["categoryWeights"]
    applicable_rules, rows = [], []

    for rule in cfg["rules"]:
        ev = by_id.get(rule["evidenceId"])
        base = {"id": rule["id"], "category": rule["category"], "label": rule["label"], "evidenceIds": [rule["evidenceId"]], "direction": rule["direction"],
                "positive": rule["positive"], "negative": rule["negative"], "unit": rule["unit"], "weight": rule["weight"]}
        if not ev:
            rows.append({**base, "value": None, "signal": None, "band": "unavailable", "reason": "Evidence item missing"})
            applicable_rules.append(rule)
            continue
        if ev["status"] == "not_applicable":
            rows.append({**base, "value": None, "signal": None, "band": "not_applicable", "reason": ev.get("reason")})
            continue
        applicable_rules.append(rule)
        if ev["status"] != "ok" or not is_num(ev["value"]):
            band = "not_meaningful" if ev["status"] == "not_meaningful" else "not_comparable" if ev["status"] == "not_comparable" else "unavailable"
            rows.append({**base, "value": None, "signal": None, "band": band, "reason": ev.get("reason") or ev["status"]})
            continue
        sig = signal_for(rule, ev["value"])
        rows.append({**base, "value": ev["value"], "signal": sig, "band": "positive" if sig > 0 else "negative" if sig < 0 else "neutral", "reason": None})

    cat_app_w = {}
    for r in applicable_rules:
        cat_app_w[r["category"]] = cat_app_w.get(r["category"], 0) + r["weight"]
    for row in rows:
        row["effectiveWeight"] = 0 if row["band"] == "not_applicable" else (cat_w.get(row["category"], 0)) * (row["weight"] / cat_app_w[row["category"]])

    scored = [r for r in rows if r["signal"] is not None]
    total_applicable = seq_sum(r["effectiveWeight"] for r in rows if r["band"] != "not_applicable")
    have_w = seq_sum(r["effectiveWeight"] for r in scored)
    completeness = have_w / total_applicable if total_applicable > 0 else 0

    categories = {}
    for c in cat_w:
        rs = [r for r in scored if r["category"] == c]
        wsum = seq_sum(r["weight"] for r in rs)
        categories[c] = {"weight": cat_w[c], "score": r2(seq_sum(r["signal"] * r["weight"] for r in rs) / wsum) if wsum else None,
                         "rulesScored": len(rs), "rulesApplicable": len([r for r in rows if r["category"] == c and r["band"] != "not_applicable"])}
    avail = [(k, v) for k, v in categories.items() if v["score"] is not None]
    cw_sum = seq_sum(v["weight"] for _, v in avail)
    score = seq_sum(v["weight"] * v["score"] for _, v in avail) / cw_sum if cw_sum else None

    P = seq_sum(r["effectiveWeight"] for r in scored if r["signal"] > 0)
    N = seq_sum(r["effectiveWeight"] for r in scored if r["signal"] < 0)
    Z = seq_sum(r["effectiveWeight"] for r in scored if r["signal"] == 0)

    def agreement_for(verdict):
        if not scored:
            return None
        if verdict in ("BUY", "AVOID") and P + N > 0:
            return abs(P - N) / (P + N)
        return (Z + abs(P - N)) / (P + N + Z)

    v = cfg["verdict"]
    notes, gate = [], []
    if completeness < v["minCompleteness"]:
        gate.append(f"only {js_round(completeness * 100)}% of the scorecard weight has data (minimum {js_round(v['minCompleteness'] * 100)}%)")
    if len(avail) < v["minCategories"]:
        gate.append(f"only {len(avail)} categories have data (minimum {v['minCategories']})")
    if categories["profitability"]["score"] is None:
        gate.append("no profitability evidence")
    if gate:
        verdict = "INSUFFICIENT DATA"
        notes.extend(gate)
    elif score >= v["buyAtLeast"]:
        vetoed = [c for c in v["buyVeto"]["categories"] if categories[c]["score"] is not None and categories[c]["score"] <= v["buyVeto"]["categoryScoreAtMost"]]
        if vetoed:
            verdict = "HOLD"
            notes.append(f"score qualifies for BUY but {', '.join(vetoed)} scored at or below {_js_num(v['buyVeto']['categoryScoreAtMost'])} (veto)")
        elif completeness < v["buyMinCompleteness"]:
            verdict = "HOLD"
            notes.append(f"score qualifies for BUY but data completeness {js_round(completeness * 100)}% is below the {js_round(v['buyMinCompleteness'] * 100)}% required for BUY")
        else:
            verdict = "BUY"
    elif score <= v["avoidAtMost"]:
        verdict = "AVOID"
    else:
        verdict = "HOLD"

    agreement = agreement_for(verdict)
    conf_value = None if verdict == "INSUFFICIENT DATA" or agreement is None else r2(completeness * agreement)
    cl = v["confidenceLabels"]
    label = "n/a" if conf_value is None else "High" if conf_value >= cl["high"] and completeness >= cl["highMinCompleteness"] else "Medium" if conf_value >= cl["medium"] else "Low"

    return {
        "draft": cfg["version"] != "1.0", "status": cfg["status"], "version": cfg["version"], "notice": cfg["notice"], "subtitle": cfg.get("subtitle"),
        "categoryLabels": cfg.get("categoryLabels"), "symbol": evidence["symbol"], "generatedAt": evidence.get("generatedAt"),
        "verdict": verdict, "score": r2(score), "confidence": {"value": conf_value, "label": label, "completeness": r2(completeness), "agreement": r2(agreement)},
        "notes": notes, "caveats": evidence.get("caveats") or [], "categories": categories,
        "rules": [{**r, "effectiveWeight": js_round(r["effectiveWeight"] * 10000) / 10000} for r in rows],
        "counts": {"positive": len([r for r in scored if r["signal"] > 0]), "neutral": len([r for r in scored if r["signal"] == 0]),
                   "negative": len([r for r in scored if r["signal"] < 0]),
                   "unavailable": len([r for r in rows if r["signal"] is None and r["band"] != "not_applicable"]),
                   "notApplicable": len([r for r in rows if r["band"] == "not_applicable"])},
    }


def _js_num(x):
    return str(int(x)) if isinstance(x, float) and x.is_integer() else str(x)
