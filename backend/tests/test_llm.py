"""Port of backend/test/llm.test.js. A scripted httpx.MockTransport stands in for both provider APIs."""
import json

import httpx

from app import logger
from app.llm.chain import Chain, default_chain
from app.llm.providers import Gemini, Groq, LLMError, normalise
from app.config import load_config

KEY = "SECRET-KEY-VALUE-123"


def mock(script):
    """script[model] = list of behaviours consumed one per request: int = HTTP status, "empty" = 200 with no text, str = 200 with that text."""
    calls = []

    def handler(req: httpx.Request) -> httpx.Response:
        body = req.content.decode()
        is_gem = ":generateContent" in req.url.path
        model = req.url.path.split("/models/")[1].split(":")[0] if is_gem else json.loads(body)["model"]
        calls.append({"model": model, "auth": req.headers.get("x-goog-api-key") or req.headers.get("authorization"), "url": str(req.url), "body": body})
        step = (script.get(model) or []).pop(0)
        if isinstance(step, int):
            return httpx.Response(step, json={"error": {"message": f"echo {body[:40]}"}})
        text = "" if step == "empty" else step
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": text}]}}]} if is_gem else {"choices": [{"message": {"content": text}}]})
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return calls, client


def mk_chain(client, **extra):
    async def nosleep(ms):
        return None
    tiers = [Gemini(KEY, "g-primary", "http://x", client), Gemini(KEY, "g-fallback", "http://x", client), Groq(KEY, "groq-model", "http://x", client)]
    return Chain(tiers, attempts=3, sleep=extra.pop("sleep", nosleep), random=extra.pop("random", lambda: 0.5), **extra)


async def test_happy_path():
    calls, c = mock({"g-primary": ['{"a":1}']})
    r = await mk_chain(c).generate_json({"prompt": "p"})
    assert r["status"] == "ok" and r["tier"] == "gemini" and r["model"] == "g-primary" and r["text"] == '{"a":1}' and len(calls) == 1


async def test_503_then_success_same_tier():
    calls, c = mock({"g-primary": [503, '{"ok":true}']})
    r = await mk_chain(c).generate_json({"prompt": "p"})
    assert r["model"] == "g-primary"
    assert [(a["attempt"], a["outcome"], a.get("httpStatus")) for a in r["attempts"]] == [(1, "retryable", 503), (2, "ok", None)]


async def test_fallback_and_backoff():
    calls, c = mock({"g-primary": [503, 429, "empty"], "g-fallback": ['{"from":"fallback"}']})
    sleeps = []

    async def sl(ms):
        sleeps.append(ms)
    r = await mk_chain(c, sleep=sl, random=lambda: 1).generate_json({"prompt": "p"})
    assert r["model"] == "g-fallback" and len([x for x in calls if x["model"] == "g-primary"]) == 3
    assert sleeps == [600, 1200]


async def test_groq_after_both_gemini_fail():
    calls, c = mock({"g-primary": [503] * 3, "g-fallback": [500] * 3, "groq-model": ['{"from":"groq"}']})
    r = await mk_chain(c).generate_json({"prompt": "p"})
    assert r["tier"] == "groq" and r["model"] == "groq-model" and len(r["attempts"]) == 7


async def test_fatal_skips_tier_without_retry():
    calls, c = mock({"g-primary": [404], "g-fallback": [401], "groq-model": ['{"x":1}']})
    r = await mk_chain(c).generate_json({"prompt": "p"})
    assert r["tier"] == "groq" and len([x for x in calls if x["model"] != "groq-model"]) == 2


async def test_all_fail_unavailable_no_raw_text_no_key_in_logs():
    lines = []
    old = logger._sink["write"]
    logger._sink["write"] = lines.append
    try:
        calls, c = mock({"g-primary": [503] * 3, "g-fallback": [503] * 3, "groq-model": [429] * 3})
        r = await mk_chain(c).generate_json({"prompt": "p"})
    finally:
        logger._sink["write"] = old
    assert r["status"] == "unavailable" and "text" not in r and len(r["attempts"]) == 9
    assert KEY not in json.dumps(r) and "echo" not in json.dumps(r)
    assert KEY not in "\n".join(lines)
    assert any("llm.all_tiers_failed" in x for x in lines)
    assert any('"event": "llm.attempt"' in x and '"tier": "groq"' in x for x in lines)


async def test_timeout_retryable_and_missing_key_fatal():
    def slow(req):
        raise httpx.ReadTimeout("slow")
    c = httpx.AsyncClient(transport=httpx.MockTransport(slow))

    async def nosleep(ms):
        return None
    r = await Chain([Gemini(KEY, "m", "http://x", c)], attempts=2, timeout_ms=80, sleep=nosleep).generate_json({"prompt": "p"})
    assert r["status"] == "unavailable" and [a["code"] for a in r["attempts"]] == ["TIMEOUT", "TIMEOUT"]
    r2 = await Chain([Gemini(None, "m", "http://x", c)], attempts=3, sleep=nosleep).generate_json({"prompt": "p"})
    assert len(r2["attempts"]) == 1


async def test_keys_travel_in_headers_only():
    calls, c = mock({"g-primary": ['{"a":1}']})
    await mk_chain(c).generate_json({"prompt": "p"})
    assert calls[0]["auth"] == KEY and KEY not in calls[0]["url"] and KEY not in calls[0]["body"]


def _status_error(status, body):
    req = httpx.Request("POST", "http://x")
    return httpx.HTTPStatusError("x", request=req, response=httpx.Response(status, json=body, request=req))


def test_error_code_kept_message_dropped():
    a = normalise(_status_error(429, {"error": {"code": "rate_limit_exceeded", "message": "secret echo " + KEY}}))
    assert (a.kind, a.status, a.code) == ("retryable", 429, "rate_limit_exceeded") and KEY not in str(a)
    assert normalise(_status_error(400, {"error": {"code": "json_validate_failed"}})).kind == "retryable"
    assert normalise(_status_error(400, {"error": {"code": "invalid_request_error"}})).kind == "fatal"
    assert normalise(_status_error(400, {"error": {"code": "has spaces and ${KEY}"}})).code is None


async def test_groq_reasoning_effort_only_for_gpt_oss():
    bodies = []

    def handler(req):
        bodies.append(json.loads(req.content))
        return httpx.Response(200, json={"choices": [{"message": {"content": "{}"}}]})
    c = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    await Groq(KEY, "openai/gpt-oss-120b", "http://x", c).generate_json(prompt="p")
    assert bodies[-1]["reasoning_effort"] == "low"
    await Groq(KEY, "qwen/qwen3.8-27b", "http://x", c).generate_json(prompt="p")
    assert "reasoning_effort" not in bodies[-1]


async def test_abort_signal_stops_before_calling():
    from app.util import Signal
    calls, c = mock({"g-primary": ['{"a":1}']})
    s = Signal()
    s.abort()
    r = await mk_chain(c).generate_json({"prompt": "p", "signal": s})
    assert r["status"] == "unavailable" and r["cancelled"] is True and calls == []


def test_default_chain_tiers_and_debug_fail():
    cfg = load_config({"GEMINI_API_KEY": "k", "GROQ_API_KEY": "k"}, read_dotenv=False)
    ch = default_chain(cfg)
    assert [(t.name, t.model) for t in ch.tiers] == [("gemini", "gemini-2.5-flash"), ("gemini", "gemini-3.5-flash-lite"), ("groq", "openai/gpt-oss-120b")]
    assert default_chain(load_config({"GEMINI_API_KEY": "k"}, read_dotenv=False)).tiers[-1].name == "gemini"
    assert default_chain(load_config({}, read_dotenv=False)).tiers == []


async def test_debug_fail_primary_and_all():
    import pytest
    cfg = load_config({"GEMINI_API_KEY": "k", "GROQ_API_KEY": "k", "LLM_DEBUG_FAIL": "primary"}, read_dotenv=False)
    ch = default_chain(cfg, sleep=lambda ms: _noop(), random=lambda: 0.5)
    t0 = ch.tiers[0]
    with pytest.raises(LLMError):
        await t0.generate_json()
    assert ch.tiers[1].__class__.__name__ == "Gemini"
    cfg_all = load_config({"GEMINI_API_KEY": "k", "GROQ_API_KEY": "k", "LLM_DEBUG_FAIL": "all"}, read_dotenv=False)
    ch_all = default_chain(cfg_all, sleep=lambda ms: _noop(), random=lambda: 0.5)
    r = await ch_all.generate_json({"prompt": "p"})
    assert r["status"] == "unavailable" and len(r["attempts"]) == 9


async def _noop():
    return None
