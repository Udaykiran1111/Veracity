"""LLM provider implementations (plain httpx REST calls to the Gemini and Groq APIs).
Interface: Provider(name, model).generate_json(system, prompt, temperature, maxTokens, timeoutMs, signal) -> str.
Errors are normalised to LLMError(kind="retryable"|"fatal", status, code) with NO provider message text (provider bodies can echo request content)."""
import re
from urllib.parse import quote

import httpx


class LLMError(Exception):
    def __init__(self, kind, status=None, code=None):
        super().__init__(f"llm {kind}{f' http {status}' if status else ''}{f' {code}' if code else ''}")
        self.kind, self.status, self.code = kind, status, code


RETRYABLE_STATUS = {408, 425, 429, 500, 502, 503, 504}


def normalise(e) -> LLMError:
    if isinstance(e, LLMError):
        return e
    if isinstance(e, httpx.HTTPStatusError):
        status = e.response.status_code
        code = None
        try:
            err = (e.response.json() or {}).get("error") or {}
            raw = err.get("code") if err.get("code") is not None else err.get("status")
            code = raw if isinstance(raw, str) and re.fullmatch(r"[A-Za-z_]{3,40}", raw) else None
        except Exception:
            pass
        if status == 400 and code == "json_validate_failed":
            return LLMError("retryable", status, code)
        return LLMError("retryable" if status in RETRYABLE_STATUS else "fatal", status, code)
    if isinstance(e, httpx.TimeoutException):
        return LLMError("retryable", code="TIMEOUT")
    if isinstance(e, (httpx.ConnectError, httpx.ReadError, httpx.RemoteProtocolError, httpx.NetworkError)):
        return LLMError("retryable", code="ECONNRESET")
    return LLMError("fatal", code="UNKNOWN")


class _Base:
    def __init__(self, name, model, api_key, base_url, client=None):
        self.name, self.model, self.api_key, self.base_url, self._client = name, model, api_key, base_url, client

    async def _post(self, url, headers, body, timeout_ms):
        if self._client is not None:
            r = await self._client.post(url, headers=headers, json=body, timeout=timeout_ms / 1000)
        else:
            async with httpx.AsyncClient() as c:
                r = await c.post(url, headers=headers, json=body, timeout=timeout_ms / 1000)
        r.raise_for_status()
        return r.json()


class Gemini(_Base):
    def __init__(self, api_key, model, base_url, client=None):
        super().__init__("gemini", model, api_key, base_url, client)

    async def generate_json(self, system=None, prompt="", temperature=0.1, maxTokens=4096, timeoutMs=30_000, signal=None, **_):
        if not self.api_key:
            raise LLMError("fatal", code="NO_KEY")
        try:
            body = {"contents": [{"role": "user", "parts": [{"text": prompt}]}],
                    "generationConfig": {"temperature": temperature, "maxOutputTokens": maxTokens, "responseMimeType": "application/json"}}
            if system:
                body["systemInstruction"] = {"parts": [{"text": system}]}
            data = await self._post(f"{self.base_url}/v1beta/models/{quote(self.model, safe='')}:generateContent",
                                    {"x-goog-api-key": self.api_key, "content-type": "application/json"}, body, timeoutMs)
            parts = (((data.get("candidates") or [{}])[0].get("content") or {}).get("parts")) or []
            text = "".join((p.get("text") or "") for p in parts if not p.get("thought")).strip()
            if not text:
                raise LLMError("retryable", code="EMPTY")
            return text
        except Exception as e:
            raise normalise(e) from None


class Groq(_Base):
    def __init__(self, api_key, model, base_url, client=None):
        super().__init__("groq", model, api_key, base_url, client)

    async def generate_json(self, system=None, prompt="", temperature=0.1, maxTokens=4096, timeoutMs=30_000, signal=None, **_):
        if not self.api_key:
            raise LLMError("fatal", code="NO_KEY")
        try:
            body = {"model": self.model, "temperature": temperature, "max_tokens": maxTokens, "response_format": {"type": "json_object"},
                    "messages": ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": prompt}]}
            if "gpt-oss" in self.model:
                body["reasoning_effort"] = "low"     # hidden reasoning tokens: "low" keeps one narrative inside Groq's per-minute token limit
            data = await self._post(f"{self.base_url}/chat/completions", {"authorization": f"Bearer {self.api_key}", "content-type": "application/json"}, body, timeoutMs)
            text = str((((data.get("choices") or [{}])[0].get("message") or {}).get("content")) or "").strip()
            if not text:
                raise LLMError("retryable", code="EMPTY")
            return text
        except Exception as e:
            raise normalise(e) from None
