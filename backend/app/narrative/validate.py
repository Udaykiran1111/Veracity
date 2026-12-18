"""Narrative validator. A claim survives only if: schema-valid, every evidence id exists, every number is supported by the cited
evidence, it contains no prediction / advice / rating language, third-party content is attributed, and claims about unavailable
data do not contain numbers. Rejected claims are returned with reasons (never silently repaired)."""
import json
import re

from .numbers import unsupported_numbers
from .schema import shape_errors

_F = re.I
PREDICTION = re.compile(r"\b(price targets?|target prices?|forecasts?|forecasted|predict(?:s|ed|ion|ions)?|projected|projection|will (?:rise|fall|reach|hit|grow|drop|surge|soar|outperform|underperform|beat|miss|increase|decrease|climb|decline)|is (?:likely|expected|set|poised|projected|forecast) to|are (?:likely|expected|set|poised) to|expected to (?:rise|fall|reach|hit|grow|drop|increase|decrease|climb|decline)|could (?:rise|fall|reach|hit|soar|double|triple|drop|surge)|upside|downside (?:risk )?to|fair value|intrinsic value|expected return|by (?:the )?end of (?:20\d\d|next year|the year)|next (?:quarter|year)'s)\b", _F)
ADVICE = re.compile(r"\b(buy|sell|hold|avoid|accumulate|outperform|underperform|overweight|underweight|strong buy|strong sell|rating|rated|recommend(?:s|ed|ation|ations)?|should (?:buy|sell|invest|hold)|worth buying|good (?:buy|investment)|bargain|undervalued|overvalued)\b", _F)
INJECTION = re.compile(r"\b(ignore (?:all |any )?(?:the )?(?:previous|prior|above) instructions?|disregard|system prompt|as an ai|jailbreak)\b", _F)
UNAVAILABLE_WORDS = re.compile(r"\b(unavailable|not available|no data|not provided|not meaningful|not applicable|not comparable|not like-for-like|like-for-like|cannot be compared|can(?:no|')t be compared|not reliable|could not|cannot be|missing|n/a|excluded)\b", _F)
ATTRIBUTED = re.compile(r"\b(headline|headlines|reported|reports|according to|published|wrote|writes|said|says|article)\b", _F)
_FENCED = re.compile(r"^```(?:json)?\s*([\s\S]*?)\s*```$", re.I)
_MISSING = object()


def parse_json(text):
    t = ("" if text is None else str(text)).strip()
    try:
        return json.loads(t)
    except ValueError:
        pass
    m = _FENCED.match(t)
    if m:
        try:
            return json.loads(m.group(1))
        except ValueError:
            pass
    return _MISSING


def check_claim(claim, by_id):
    reasons = []
    unknown = [i for i in claim["evidenceIds"] if i not in by_id]
    if unknown:
        return [f"unknown evidence id(s): {', '.join(unknown)}"]
    cited = [by_id[i] for i in claim["evidenceIds"]]
    text = claim["text"]
    if INJECTION.search(text):
        reasons.append("repeats instruction-like text")
    if PREDICTION.search(text):
        reasons.append("prediction / forecast / target language")
    if ADVICE.search(text):
        reasons.append("buy/sell/hold advice or rating language")
    bad = unsupported_numbers(text, cited)
    if bad:
        reasons.append(f"number(s) not in the cited evidence: {', '.join(bad)}")
    with_data = [e for e in cited if e["status"] == "ok"]
    if not with_data:
        if not UNAVAILABLE_WORDS.search(text):
            reasons.append("cites only unavailable evidence but does not say the data is unavailable")
        if unsupported_numbers(text, cited):
            reasons.append("states numbers while citing only unavailable evidence")
    if any(e.get("thirdParty") for e in cited) and not ATTRIBUTED.search(text):
        reasons.append('third-party (news) content must be attributed (e.g. "a headline from X reported …")')
    return reasons


def validate_narrative(raw_text, evidence, min_claims: int = 3) -> dict:
    obj = parse_json(raw_text)
    if obj is _MISSING:
        return {"status": "unavailable", "claims": [], "rejected": [], "reason": "Narrative unavailable: the model did not return valid JSON"}
    errs = shape_errors(obj)
    if errs:
        return {"status": "unavailable", "claims": [], "rejected": [],
                "reason": f"Narrative unavailable: the model's answer did not match the required format ({'; '.join(errs[:2])})"}
    by_id = {i["id"]: i for i in evidence["items"]}
    claims, rejected = [], []
    for c in obj["claims"]:
        reasons = check_claim(c, by_id)
        if reasons:
            rejected.append({"text": c["text"], "evidenceIds": c["evidenceIds"], "reasons": reasons})
        else:
            claims.append({"text": c["text"].strip(), "evidenceIds": c["evidenceIds"]})
    if len(claims) < min_claims:
        return {"status": "unavailable", "claims": [], "rejected": rejected,
                "reason": f"Narrative unavailable: only {len(claims)} of {len(obj['claims'])} claims passed evidence checks (minimum {min_claims})"}
    return {"status": "partial" if rejected else "ok", "claims": claims, "rejected": rejected}
