"""Research agent: evidence -> scorecard -> grounded narrative, emitting a stage event as each stage REALLY finishes.
Stages: validated, profile, prices, financials, news, peers (parallel), evidence, scorecard, narrative, done.
Failures are never cached; the narrative is cached only when its evidence hash is unchanged and it passed validation."""
import hashlib
import time
from datetime import datetime, timezone

from .. import logger as log
from ..narrative.generate import generate_narrative
from ..report.render import js_json
from ..scorecard.scorecard import DEFAULT_RULES as RULES, evaluate
from ..util import iso_ms


def evidence_hash(evidence):
    payload = [RULES["version"], evidence["symbol"], [[i["id"], i["status"], i["value"], i.get("rawValue")] for i in evidence["items"]]]
    return hashlib.sha1(js_json(payload).encode()).hexdigest()[:20]


class AbortedError(Exception):
    code = "ABORTED"


class ResearchService:
    def __init__(self, evidence_service, chain, cache, ttl, now=None):
        self.evidence_service, self.chain, self.cache, self.ttl = evidence_service, chain, cache, ttl
        self.now = now or (lambda: time.time() * 1000)

    async def run(self, symbol, emit=None, signal=None, narrative=True):
        emit = emit or (lambda event, data: None)
        sym, now = symbol.upper(), self.now
        t0 = now()
        stages = []

        def stage(e):
            stages.append(e)
            emit("stage", e)

        def check():
            if signal is not None and signal.aborted:
                raise AbortedError("aborted")
        evidence = await self.evidence_service.collect(sym, on_stage=stage, signal=signal)
        check()
        ts = now()
        c = evidence["counts"]
        stage({"stage": "evidence", "status": "ok" if c["unavailable"] == 0 else "partial" if c["ok"] > 0 else "unavailable", "durationMs": round(now() - ts),
               "summary": {"items": c["total"], "ok": c["ok"], "unavailable": c["unavailable"], "other": c["other"], "sections": {k: v["status"] for k, v in evidence["sections"].items()}}})
        ts = now()
        scorecard = evaluate(evidence)
        stage({"stage": "scorecard", "status": "partial" if scorecard["verdict"] == "INSUFFICIENT DATA" else "ok", "durationMs": round(now() - ts),
               "summary": {"verdict": scorecard["verdict"], "score": scorecard["score"], "confidence": scorecard["confidence"]}})
        check()
        narr = {"status": "unavailable", "reason": "Narrative not requested", "claims": [], "rejected": []}
        h = evidence_hash(evidence)
        if narrative:
            tn = now()
            cached = self.cache.get(f"narr:{h}")
            if cached:
                narr = {**cached, "cached": True}
            else:
                narr = await generate_narrative(self.chain, evidence, signal=signal)
                if narr["status"] in ("ok", "partial"):
                    self.cache.set(f"narr:{h}", narr, self.ttl["researchNarrative"])
            check()
            stage({"stage": "narrative", "status": narr["status"], "durationMs": round(now() - tn),
                   "summary": {"tier": narr.get("tier"), "model": narr.get("model"), "claims": len(narr["claims"]), "rejected": len(narr["rejected"]), "cached": bool(narr.get("cached")), "reason": narr.get("reason")}})
        result = {"symbol": sym, "generatedAt": iso_ms(now()), "evidence": evidence, "scorecard": scorecard, "narrative": narr,
                  "meta": {"durationMs": round(now() - t0), "evidenceHash": h, "stages": stages, "scorecardVersion": RULES["version"]}}
        if evidence["counts"]["ok"] > 0 and narr["status"] in ("ok", "partial"):
            self.cache.set(f"research:{sym}", result, self.ttl["researchResult"])
        emit("stage", {"stage": "done", "status": "partial" if narr["status"] == "unavailable" and narrative else "ok", "durationMs": round(now() - t0), "summary": {"verdict": scorecard["verdict"]}})
        log.info("research.done", symbol=sym, ms=round(now() - t0), verdict=scorecard["verdict"], narrative=narr["status"])
        return result

    async def latest(self, symbol, fresh=False, **opts):
        hit = self.cache.get(f"research:{symbol.upper()}")
        return hit if hit and not fresh else await self.run(symbol, **opts)


_ = datetime, timezone
