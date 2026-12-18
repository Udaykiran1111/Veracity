"""HTTP routes (paths, params, JSON shapes and SSE events are the API contract the frontend and contract/test_contract.py rely on)."""
from __future__ import annotations

import asyncio
import json
import re
import time

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response, StreamingResponse

from .. import logger as log
from ..errors import ApiError, send_error
from ..report.render import render_html, render_markdown
from ..search_params import parse_types
from ..security import RateLimiter, is_valid_symbol, parse_symbols
from ..services.search import search as run_search
from ..util import Signal, iso_ms, iso_now

SSE_HEADERS = {"Cache-Control": "no-cache, no-transform", "Connection": "keep-alive", "X-Accel-Buffering": "no"}


def symbol_param(symbol: str) -> str:
    if not is_valid_symbol(symbol):
        raise ApiError(400, "BAD_SYMBOL", "Invalid symbol")
    return symbol.upper()


def sse(event, data):
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False, separators=(',', ':'), default=str)}\n\n"


def sse_response(gen, release=None):
    # cleanup (unsubscribe, counters, task cancel) runs in the generator's `finally`, which Starlette triggers when the client disconnects
    return StreamingResponse(gen, media_type="text/event-stream; charset=utf-8", headers=SSE_HEADERS)


def ok_env(env, **extra):
    return JSONResponse({"success": True, **env, **extra})


def _limit(limiter: RateLimiter, request: Request):
    allowed, _, retry = limiter.check(request.client.host if request.client else "unknown")
    if not allowed:
        raise ApiError(429, "RATE_LIMITED", f"Too many requests ({limiter.name}). Retry in {retry}s.", retryAfter=retry)


def register(app, S):
    r = APIRouter()
    cfg = S.cfg
    heavy = RateLimiter(60_000, 10, "analysis")
    ask_limit = RateLimiter(60_000, 20, "ask")

    async def guarded(symbol, coro):
        try:
            return await coro
        except ApiError:
            raise
        except asyncio.CancelledError:
            raise
        except Exception as err:
            return send_error(err, symbol=symbol)

    # ------------------------------------------------------------------ quotes
    sse_cfg = {"max_per_ip": 5, "max_total": 200, "heartbeat_ms": 15_000, **(getattr(S, "sse_limits", None) or {})}
    per_ip: dict = {}
    total = {"n": 0}

    @r.get("/api/quotes")
    async def quotes(request: Request, symbols: str | None = None):
        p = parse_symbols(symbols)
        if "error" in p:
            return JSONResponse({"success": False, "code": "BAD_REQUEST", "message": p["error"]}, status_code=400)
        try:
            from ..freshness import to_view
            key = "quotes:" + ",".join(sorted(p["symbols"]))

            async def load():
                fetched = time.time() * 1000
                return [to_view(q, fetched) for q in await S.provider.quotes(p["symbols"])]
            qs = await S.cache.wrap(key, S.ttl["quoteSnapshot"], load, should_cache=lambda v: isinstance(v, list) and len(v) > 0)
            found = {q["symbol"] for q in qs}
            return {"success": True, "quotes": qs, "unavailable": [s for s in p["symbols"] if s not in found]}
        except Exception as err:
            return send_error(err)

    @r.get("/api/quotes/stream")
    async def quotes_stream(request: Request, symbols: str | None = None):
        p = parse_symbols(symbols)
        if "error" in p:
            return JSONResponse({"success": False, "code": "BAD_REQUEST", "message": p["error"]}, status_code=400)
        ip = request.client.host if request.client else "unknown"
        if per_ip.get(ip, 0) >= sse_cfg["max_per_ip"] or total["n"] >= sse_cfg["max_total"]:
            return JSONResponse({"success": False, "code": "TOO_MANY_STREAMS", "message": "Too many open streams"}, status_code=429)
        per_ip[ip] = per_ip.get(ip, 0) + 1
        total["n"] += 1
        released = {"v": False}

        def release():
            if released["v"]:
                return
            released["v"] = True
            total["n"] -= 1
            n = per_ip.get(ip, 1) - 1
            if n <= 0:
                per_ip.pop(ip, None)
            else:
                per_ip[ip] = n

        async def gen():
            q: asyncio.Queue = asyncio.Queue()
            sub = None
            try:
                yield "retry: 3000\n\n"
                sub = S.hub.subscribe(p["symbols"], lambda payload: q.put_nowait(payload))
                while not q.empty():          # a cached quote is delivered before "hello"
                    payload = q.get_nowait()
                    yield sse("unavailable" if payload.get("unavailable") else "quote", payload)
                yield sse("hello", {"symbols": sub.accepted, "rejected": sub.rejected, "serverTime": iso_now(), "source": "Yahoo Finance"})
                hb = sse_cfg["heartbeat_ms"] / 1000
                next_hb = time.monotonic() + hb
                while True:
                    try:
                        payload = await asyncio.wait_for(q.get(), timeout=max(0.0, next_hb - time.monotonic()))
                        yield sse("unavailable" if payload.get("unavailable") else "quote", payload)
                    except TimeoutError:
                        pass
                    if time.monotonic() >= next_hb:      # heartbeat on a fixed cadence, whether or not events are flowing
                        yield f": heartbeat {iso_now()}\n\n"
                        next_hb = time.monotonic() + hb
            finally:
                if sub:
                    sub.unsubscribe()
                release()
        return sse_response(gen(), release)

    @r.get("/api/quotes/_stats")
    async def quotes_stats():
        return {"success": True, "hub": S.hub.stats, "active": S.hub.active_symbols(), "openStreams": total["n"]}

    # ------------------------------------------------------------------ stocks
    @r.get("/api/stocks/_universe")
    async def universe():
        return {"success": True, "universe": S.universe.status()}

    @r.get("/api/stocks/{symbol}/stats")
    async def stats(symbol: str):
        s = symbol_param(symbol)
        return await guarded(s, _env(S.cache.wrap(f"stats:{s}", S.ttl["stats"], lambda: S.provider.get_stats(s))))

    @r.get("/api/stocks/{symbol}/statements")
    async def statements(symbol: str, type: str | None = None, period: str | None = None):
        s = symbol_param(symbol)
        kind, per = str(type or "income").lower(), str(period or "annual").lower()
        if kind not in ("income", "balance", "cashflow") or per not in ("annual", "quarterly"):
            return JSONResponse({"success": False, "code": "BAD_REQUEST", "message": "type must be income|balance|cashflow and period annual|quarterly"}, status_code=400)
        return await guarded(s, _env(S.cache.wrap(f"stmt:{s}:{kind}:{per}", S.ttl["statements"], lambda: S.provider.get_statements(s, kind, per))))

    @r.get("/api/stocks/{symbol}/about")
    async def about(symbol: str):
        s = symbol_param(symbol)
        return await guarded(s, _env(S.cache.wrap(f"about:{s}", S.ttl["about"], lambda: S.provider.get_about(s))))

    @r.get("/api/stocks/{symbol}/news")
    async def news(symbol: str):
        s = symbol_param(symbol)
        return await guarded(s, _env(S.stock_data.news_for(s)))

    @r.get("/api/stocks/{symbol}/peers")
    async def peers(symbol: str):
        s = symbol_param(symbol)
        return await guarded(s, _env(S.stock_data.peers_for(s)))

    @r.get("/api/stocks/{symbol}/chart")
    async def chart(symbol: str, range: str | None = None):
        s = symbol_param(symbol)
        rng = str(range or "1M").upper()
        ttl = S.ttl["intraday"] if rng in ("1D", "5D") else S.ttl["daily"]

        async def go():
            data = await S.cache.wrap(f"chart:{s}:{rng}", ttl, lambda: S.provider.get_chart_ohlcv(s, rng))
            return JSONResponse({"success": True, "data": data, "status": "ok", "provider": "yahoo", "fetchedAt": data["fetchedAt"], "asOf": data["asOf"]})
        return await guarded(s, go())

    @r.get("/api/stocks/{symbol}/evidence")
    async def evidence(symbol: str):
        s = symbol_param(symbol)

        async def go():
            return {"success": True, "status": "ok", "evidence": await S.evidence(s)}
        return await guarded(s, go())

    @r.get("/api/stocks/{symbol}/analysis")
    async def analysis(symbol: str, request: Request, narrative: str | None = None):
        s = symbol_param(symbol)
        _limit(heavy, request)
        want = str(narrative or "") in ("1", "true")

        async def go():
            draft = cfg.features["scorecard_draft_api"]
            res = await S.analyze(s, narrative=want, include_scorecard=draft)
            body = {"success": True, "symbol": res["symbol"], "generatedAt": res["generatedAt"], "evidence": res["evidence"], "scorecardAvailable": draft}
            if draft:
                body["scorecard"] = res["scorecard"]
            if want:
                body["narrative"] = res["narrative"]
            return body
        return await guarded(s, go())

    @r.post("/api/stocks/{symbol}/ask")
    async def ask(symbol: str, request: Request):
        s = symbol_param(symbol)
        _limit(ask_limit, request)
        try:
            body = await request.json()
        except Exception:
            raise ApiError(400, "BAD_JSON", "Malformed JSON body") from None
        question = body.get("question") if isinstance(body, dict) and isinstance(body.get("question"), str) else ""

        async def go():
            res = await S.ask(s, question)
            return JSONResponse({"success": res["status"] != "invalid", **res}, status_code=400 if res["status"] == "invalid" else 200)
        return await guarded(s, go())

    # ------------------------------------------------------------------ research + report
    active = {"n": 0}
    r_ip: dict = {}
    r_cfg = {"max_concurrent": 4, "max_per_ip": 2, "heartbeat_ms": 15_000, **(getattr(S, "research_limits", None) or {})}

    def take(ip):
        if active["n"] >= r_cfg["max_concurrent"] or r_ip.get(ip, 0) >= r_cfg["max_per_ip"]:
            return None
        active["n"] += 1
        r_ip[ip] = r_ip.get(ip, 0) + 1
        done = {"v": False}

        def release():
            if done["v"]:
                return
            done["v"] = True
            active["n"] -= 1
            n = r_ip.get(ip, 1) - 1
            if n <= 0:
                r_ip.pop(ip, None)
            else:
                r_ip[ip] = n
        return release

    @r.get("/api/research/stream/{symbol}")
    async def research_stream(symbol: str, request: Request, narrative: str | None = None):
        s = symbol_param(symbol)
        ip = request.client.host if request.client else "unknown"
        release = take(ip)
        if not release:
            return JSONResponse({"success": False, "code": "RESEARCH_BUSY", "message": "Too many research runs in progress. Try again in a moment."}, status_code=429)
        want = narrative != "0"

        async def gen():
            signal = Signal()
            q: asyncio.Queue = asyncio.Queue()
            task = None
            try:
                yield "retry: 3000\n\n"
                yield sse("hello", {"symbol": s, "serverTime": iso_now()})

                async def work():
                    try:
                        result = await S.research.run(s, emit=lambda ev, d: q.put_nowait(("evt", ev, d)), signal=signal, narrative=want)
                        q.put_nowait(("evt", "result", result))
                    except asyncio.CancelledError:
                        raise
                    except Exception as err:
                        if getattr(err, "code", None) != "ABORTED":
                            nf = getattr(err, "code", None) == "NOT_FOUND"
                            code = "SYMBOL_NOT_FOUND" if nf else "RESEARCH_FAILED"
                            log.warn("research.failed", symbol=s, error=str(err)[:160])
                            q.put_nowait(("evt", "error", {"code": code, "message": f"No data found for {s}" if nf else "The research run could not be completed. Nothing was cached; please retry."}))
                    finally:
                        q.put_nowait(("end",))
                task = asyncio.get_running_loop().create_task(work())
                hb = r_cfg["heartbeat_ms"] / 1000
                next_hb = time.monotonic() + hb
                while True:
                    item = None
                    try:
                        item = await asyncio.wait_for(q.get(), timeout=max(0.0, next_hb - time.monotonic()))
                    except TimeoutError:
                        pass
                    if time.monotonic() >= next_hb:
                        yield f": heartbeat {iso_now()}\n\n"
                        next_hb = time.monotonic() + hb
                    if item is None:
                        continue
                    if item[0] == "end":
                        break
                    yield sse(item[1], item[2])
            finally:
                signal.abort()
                if task and not task.done():
                    task.cancel()
                release()
        return sse_response(gen(), release)

    @r.get("/api/research/{symbol}")
    async def research_json(symbol: str, request: Request, narrative: str | None = None):
        s = symbol_param(symbol)
        ip = request.client.host if request.client else "unknown"
        release = take(ip)
        if not release:
            return JSONResponse({"success": False, "code": "RESEARCH_BUSY", "message": "Too many research runs in progress."}, status_code=429)
        try:
            return {"success": True, "result": await S.research.run(s, narrative=narrative != "0")}
        except asyncio.CancelledError:
            raise
        except Exception as err:
            return send_error(err, symbol=s)
        finally:
            release()

    @r.get("/api/report/{symbol}")
    async def report(symbol: str, format: str | None = None, download: str | None = None, narrative: str | None = None):
        s = symbol_param(symbol)
        fmt = str(format or "html").lower()
        if fmt not in ("md", "html"):
            return JSONResponse({"success": False, "code": "BAD_REQUEST", "message": "format must be md or html"}, status_code=400)
        try:
            result = await S.research.latest(s, narrative=narrative != "0")
            body = render_markdown(result) if fmt == "md" else render_html(result)
            headers = {"Cache-Control": "no-store"}
            if download:
                headers["Content-Disposition"] = f'attachment; filename="veracity-{re.sub(r"[^A-Za-z0-9.-]", "_", result["symbol"])}.{fmt}"'
            return Response(body, media_type="text/markdown; charset=utf-8" if fmt == "md" else "text/html; charset=utf-8", headers=headers)
        except asyncio.CancelledError:
            raise
        except Exception as err:
            return send_error(err, symbol=s)

    # ------------------------------------------------------------------ company (search, legacy chart) + legacy news
    @r.get("/api/company/search")
    async def company_search(q: str | None = None, types: str | None = None):
        qs = str(q or "").strip()
        if not qs:
            return JSONResponse({"success": False, "code": "BAD_REQUEST", "message": "Search query required"}, status_code=400)
        if len(qs) > 60:
            return JSONResponse({"success": False, "code": "BAD_REQUEST", "message": "Search query too long"}, status_code=400)
        tys = parse_types(types)
        try:
            out = await S.cache.wrap(f"search:{qs.lower()}:{'+'.join(tys)}", S.ttl["search"], lambda: run_search(S.provider, qs, tys))
            return {"success": True, "results": out["results"], "hints": out["hints"], "source": "Yahoo Finance"}
        except Exception as err:
            return send_error(err)

    @r.get("/api/company/chart/{symbol}")
    async def company_chart(symbol: str, range: str | None = None):
        sym = str(symbol or "").upper()
        rng = str(range or "1M").upper()
        if not re.match(r"^[A-Z0-9.^=-]{1,15}$", sym):
            return JSONResponse({"success": False, "code": "BAD_SYMBOL", "message": "Invalid symbol"}, status_code=400)
        key = f"chart_{sym}_{rng}"
        cached = S.cache.get(key)
        if cached:
            return {"success": True, "cache": True, "chart": cached}
        try:
            ch = await S.provider.get_chart_ohlcv(sym, rng)
            S.cache.set(key, ch, {"1D": 60, "5D": 120}.get(rng, 900))
            return {"success": True, "cache": False, "chart": ch}
        except Exception as err:
            code = getattr(err, "code", None)
            if code == "BAD_REQUEST":
                return JSONResponse({"success": False, "code": "BAD_RANGE", "message": str(err)}, status_code=400)
            if code == "NOT_FOUND" or re.search(r"not found|no data found|delisted", str(err), re.I):
                return JSONResponse({"success": False, "code": "NO_DATA", "message": f"No chart data for {sym}"}, status_code=404)
            log.warn("chart.error", symbol=sym, range=rng, error=str(err)[:120])
            return JSONResponse({"success": False, "code": "PROVIDER_ERROR", "message": "Market data provider error"}, status_code=502)

    @r.get("/api/news/{company}")
    async def legacy_news(company: str):
        c = company.upper()
        cached = S.cache.get(f"news_{c}")
        if cached:
            return {"success": True, "cache": True, "news": cached}
        news = await S.tavily.search(f"{c} latest financial news earnings guidance risks competitors")
        if news["status"] == "ok":
            S.cache.set(f"news_{c}", news, 600)
        return {"success": True, "cache": False, "news": news}

    # ------------------------------------------------------------------ market
    @r.get("/api/market/indices")
    async def indices(region: str | None = None):
        try:
            return {"success": True, **await S.market.get_indices(str(region or "us").lower())}
        except Exception as err:
            return send_error(err)

    @r.get("/api/market/movers/list")
    async def movers_list(kind: str | None = None, region: str | None = None):
        k = str(kind or "gainers").lower()
        if k not in ("gainers", "losers", "active"):
            return JSONResponse({"success": False, "code": "BAD_REQUEST", "message": "kind must be gainers, losers or active"}, status_code=400)
        try:
            return {"success": True, **await S.market.get_movers_by_kind(k, str(region or "us"))}
        except Exception as err:
            return send_error(err)

    @r.get("/api/market/news/feed")
    async def news_feed(query: str | None = None, region: str | None = None):
        q = str(query or "stock market")[:80]
        reg = "india" if str(region or "us").lower() == "india" else "us"
        try:
            if reg == "india" or region:
                res = await S.stock_data.market_news_for(reg)
                d = res.get("data") or {}
                return {"success": True, "region": reg, "status": res["status"], "reason": res.get("reason"), "missing": res.get("missing"), "sources": d.get("sources") or [],
                        "news": d.get("items") or [], "asOf": res.get("asOf")}
            return {"success": True, "query": q, "news": await S.market.get_news_feed(q, 20), "source": "Yahoo Finance"}
        except Exception as err:
            return send_error(err)

    def legacy(name):
        async def handler():
            try:
                return {"success": True, "data": await getattr(S.market, name)()}
            except Exception as err:
                return JSONResponse({"success": False, "message": str(err)}, status_code=500)
        return handler
    for path, fn in (("overview", "get_overview"), ("movers", "get_movers"), ("news", "get_news"), ("snapshot", "get_snapshot"), ("trending", "get_trending"), ("earnings", "get_earnings")):
        r.add_api_route(f"/api/market/{path}", legacy(fn), methods=["GET"])

    @r.get("/api/provider/stats")
    async def provider_stats():
        return {"success": True, "provider": S.provider.telemetry(), "quoteHub": S.hub.stats}

    app.include_router(r)


async def _env(awaitable):
    return ok_env(await awaitable)


_ = (iso_ms, Response)
