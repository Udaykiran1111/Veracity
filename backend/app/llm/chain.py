"""Tiered LLM chain: try each provider in order; per tier retry retryable failures (503/429/timeouts/empty) up to N times with
exponential backoff + jitter; fatal failures (400/401/403/404) skip to the next tier immediately. Never raises provider errors to callers
and never returns a made-up substitute: when every tier fails the result is {"status": "unavailable", "reason", "attempts"}."""
import asyncio
import random as _random
import time

from .. import logger as log
from .providers import Gemini, Groq, LLMError, normalise

ALL_FAILED = "The AI narrative service is temporarily unavailable (all model tiers failed). The evidence and rule-based results are unaffected."


class Chain:
    def __init__(self, tiers, attempts=3, base_delay_ms=600, max_delay_ms=8000, timeout_ms=30_000, sleep=None, random=None, now=None):
        self.tiers, self.attempts = tiers, attempts
        self.base_delay_ms, self.max_delay_ms, self.timeout_ms = base_delay_ms, max_delay_ms, timeout_ms
        self.sleep = sleep or (lambda ms: asyncio.sleep(ms / 1000))
        self.random = random or _random.random
        self.now = now or (lambda: time.time() * 1000)

    async def generate_json(self, req: dict) -> dict:
        trail = []
        signal = req.get("signal")
        for tier in self.tiers:
            for attempt in range(1, self.attempts + 1):
                if signal is not None and signal.aborted:
                    return {"status": "unavailable", "reason": "Cancelled by the client", "cancelled": True, "attempts": trail}
                t0 = self.now()
                try:
                    kw = {"timeoutMs": self.timeout_ms, **req}
                    text = await asyncio.wait_for(tier.generate_json(**kw), timeout=(kw["timeoutMs"] / 1000) + 5)
                    ms = round(self.now() - t0)
                    trail.append({"tier": tier.name, "model": tier.model, "attempt": attempt, "outcome": "ok", "ms": ms})
                    log.info("llm.attempt", tier=tier.name, model=tier.model, attempt=attempt, outcome="ok", ms=ms)
                    return {"status": "ok", "text": text, "tier": tier.name, "model": tier.model, "attempts": trail}
                except asyncio.CancelledError:
                    raise
                except Exception as raw:
                    e = raw if isinstance(raw, LLMError) else (LLMError("retryable", code="TIMEOUT") if isinstance(raw, asyncio.TimeoutError) else normalise(raw))
                    step = {"tier": tier.name, "model": tier.model, "attempt": attempt, "outcome": e.kind, "httpStatus": e.status, "code": e.code, "ms": round(self.now() - t0)}
                    trail.append(step)
                    log.warn("llm.attempt", **step)
                    if e.kind == "fatal":
                        break
                    if attempt < self.attempts:
                        delay = min(self.max_delay_ms, self.base_delay_ms * 2 ** (attempt - 1)) * (0.5 + self.random() * 0.5)
                        await self.sleep(delay)
            log.warn("llm.tier_exhausted", tier=tier.name, model=tier.model)
        log.error("llm.all_tiers_failed", tiers=",".join(f"{t.name}:{t.model}" for t in self.tiers))
        return {"status": "unavailable", "reason": ALL_FAILED, "attempts": trail}


class _Down:
    """Verification-only wrapper: the tier answers 503 (LLM_DEBUG_FAIL)."""

    def __init__(self, tier):
        self.name, self.model = tier.name, tier.model

    async def generate_json(self, **_):
        raise LLMError("retryable", status=503)


def default_chain(cfg, **overrides) -> Chain:
    c = cfg.llm
    tiers = []
    if cfg.keys["gemini"]:
        tiers.append(Gemini(cfg.keys["gemini"], c["primary_model"], c["gemini_base_url"]))
        tiers.append(Gemini(cfg.keys["gemini"], c["fallback_model"], c["gemini_base_url"]))
    if cfg.keys["groq"]:
        tiers.append(Groq(cfg.keys["groq"], c["groq_model"], c["groq_base_url"]))
    if c.get("debug_fail"):
        log.warn("llm.debug_fail_enabled", mode=c["debug_fail"])
        for i, t in enumerate(tiers):
            if c["debug_fail"] == "all" or (c["debug_fail"] == "primary" and i == 0):
                tiers[i] = _Down(t)
    return Chain(tiers, attempts=c["attempts"], timeout_ms=c["timeout_ms"], **overrides)
