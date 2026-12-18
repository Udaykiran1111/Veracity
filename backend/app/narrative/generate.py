"""Grounded narrative generation: LLM chain -> validator; one corrective retry when claims fail validation.
Failure is explicit ({"status": "unavailable", "reason"}) and must not be cached by callers."""
from .. import logger as log
from .prompt import build_prompt
from .validate import validate_narrative

TEMPERATURE = 0.1
RANK = {"ok": 2, "partial": 1, "unavailable": 0}


async def generate_narrative(chain, evidence, max_generations: int = 2, signal=None) -> dict:
    p = build_prompt(evidence)
    best, feedback, meta, gens, attempts = None, "", None, 0, []
    for g in range(1, max_generations + 1):
        gens += 1
        res = await chain.generate_json({"system": p["system"], "prompt": p["user"] + feedback, "temperature": TEMPERATURE, "maxTokens": 4096, "signal": signal})
        attempts.extend(res.get("attempts") or [])
        if res["status"] != "ok":
            if not best:
                return {"status": "unavailable", "reason": res.get("reason"), "claims": [], "rejected": [], "attempts": attempts}
            break
        v = validate_narrative(res["text"], evidence)
        log.info("narrative.validated", generation=g, status=v["status"], claims=len(v["claims"]), rejected=len(v["rejected"]), tier=res.get("tier"), model=res.get("model"))
        if not best or RANK[v["status"]] > RANK[best["status"]] or (v["status"] == best["status"] and len(v["claims"]) > len(best["claims"])):
            best, meta = v, {"tier": res.get("tier"), "model": res.get("model")}
        if best["status"] == "ok":
            break
        problems = [f'- "{r["text"][:90]}": {"; ".join(r["reasons"])}' for r in v["rejected"]] + ([f"- {v['reason']}"] if v.get("reason") else [])
        feedback = "\n\nYour previous answer was rejected for these problems. Fix them and answer again using only the evidence:\n" + "\n".join(problems[:8])
    return {**best, **(meta or {}), "generations": gens, "attempts": attempts}
