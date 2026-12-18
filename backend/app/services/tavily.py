"""Tavily web search (optional key). Real results or an explicit {"status": "unavailable", "reason"}; never invented headlines, URLs or timestamps."""
import httpx

from .. import logger as log
from ..util import iso_now


def _unavailable(reason):
    return {"status": "unavailable", "reason": reason, "articles": [], "highlights": [], "summary": ""}


class Tavily:
    def __init__(self, api_key=None, client=None, base_url="https://api.tavily.com"):
        self.api_key, self.client, self.base_url = api_key, client, base_url

    async def search(self, query):
        if not self.api_key:
            return _unavailable("News source not configured (TAVILY_API_KEY missing)")
        body = {"api_key": self.api_key, "query": query, "search_depth": "advanced", "topic": "news", "max_results": 8, "include_answer": True, "include_images": False, "include_raw_content": False}
        try:
            if self.client is not None:
                r = await self.client.post(f"{self.base_url}/search", json=body, timeout=30)
            else:
                async with httpx.AsyncClient() as c:
                    r = await c.post(f"{self.base_url}/search", json=body, timeout=30)
            r.raise_for_status()
            data = r.json() or {}
        except httpx.HTTPStatusError as e:
            log.warn("tavily.failed", status=e.response.status_code)
            return _unavailable(f"News source request failed ({e.response.status_code})")
        except Exception as e:
            log.warn("tavily.failed", error=type(e).__name__)
            return _unavailable(f"News source request failed ({type(e).__name__ if not isinstance(e, httpx.TimeoutException) else 'ETIMEDOUT'})")
        answer = data.get("answer") or ""
        return {
            "status": "ok", "source": "Tavily", "fetchedAt": iso_now(), "summary": answer,
            "highlights": [ln.strip().rstrip(".") for ln in answer.split(". ") if len(ln.strip()) > 15][:3] if answer else [],
            "articles": [{"title": a.get("title"), "url": a.get("url"), "publishedDate": a.get("published_date") or None,
                          "score": a.get("score") if isinstance(a.get("score"), (int, float)) else None, "content": a.get("content") or ""} for a in data.get("results") or []],
            "responseTime": data.get("response_time"), "requestId": data.get("request_id") or None,
        }
