"""Optional dense retrieval: Gemini embeddings (gemini-embedding-001, 256 dims), stored in Postgres as plain double precision[]
(no pgvector); cosine similarity in Python. Any failure => keyword-only retrieval, logged once. Memory store when no DB."""
import hashlib
import math

import httpx

from .. import logger as log

DIMS = 256


def hash_key(model, text):
    return hashlib.sha1(f"{model}|{DIMS}|{text}".encode()).hexdigest()


def cosine(a, b):
    d = na = nb = 0.0
    for x, y in zip(a, b):
        d += x * y
        na += x * x
        nb += y * y
    return d / math.sqrt(na * nb) if na and nb else 0


class VectorStore:
    """Memory cache with an optional asyncpg pool behind it (table created on demand with raw SQL; no migration needed)."""

    def __init__(self, pool=None, memory=None):
        self.pool, self.memory, self._ready = pool, memory if memory is not None else {}, None

    async def _ensure(self):
        if self._ready is None:
            if not self.pool:
                self._ready = False
            else:
                try:
                    await self.pool.execute("CREATE TABLE IF NOT EXISTS chunk_embeddings (key text PRIMARY KEY, model text NOT NULL, vector double precision[] NOT NULL, created_at timestamptz DEFAULT now())")
                    self._ready = True
                except Exception as e:
                    log.warn("rag.store_unavailable", error=str(e)[:80])
                    self._ready = False
        return self._ready

    async def get_many(self, keys):
        out = {k: self.memory[k] for k in keys if k in self.memory}
        missing = [k for k in keys if k not in out]
        if missing and await self._ensure():
            try:
                for r in await self.pool.fetch("SELECT key, vector FROM chunk_embeddings WHERE key = ANY($1::text[])", missing):
                    out[r["key"]] = list(r["vector"])
                    self.memory[r["key"]] = out[r["key"]]
            except Exception as e:
                log.warn("rag.store_read_failed", error=str(e)[:80])
        return out

    async def put_many(self, entries, model):
        for k, v in entries:
            self.memory[k] = v
        if entries and await self._ensure():
            try:
                for k, v in entries:
                    await self.pool.execute("INSERT INTO chunk_embeddings (key, model, vector) VALUES ($1, $2, $3::double precision[]) ON CONFLICT (key) DO NOTHING", k, model, v)
            except Exception as e:
                log.warn("rag.store_write_failed", error=str(e)[:80])


class Embedder:
    def __init__(self, api_key, base_url, model="gemini-embedding-001", store=None, client=None, timeout_ms=20000):
        self.api_key, self.base_url, self.model, self.store, self.client, self.timeout = api_key, base_url, model, store, client, timeout_ms / 1000
        self.available = bool(api_key)
        self._warned = False

    def _warn(self, why):
        if not self._warned:
            self._warned = True
            log.warn("rag.embeddings_unavailable", reason=why, fallback="keyword-only")

    async def _embed(self, texts, task_type):
        body = {"requests": [{"model": f"models/{self.model}", "content": {"parts": [{"text": t[:2000]}]}, "taskType": task_type, "outputDimensionality": DIMS} for t in texts]}
        url = f"{self.base_url}/v1beta/models/{self.model}:batchEmbedContents"
        if self.client is not None:
            r = await self.client.post(url, headers={"x-goog-api-key": self.api_key}, json=body, timeout=self.timeout)
        else:
            async with httpx.AsyncClient() as c:
                r = await c.post(url, headers={"x-goog-api-key": self.api_key}, json=body, timeout=self.timeout)
        r.raise_for_status()
        v = [e.get("values") for e in (r.json().get("embeddings") or [])]
        if len(v) != len(texts) or any(not isinstance(x, list) or len(x) != DIMS for x in v):
            raise ValueError("bad embedding response")
        return v

    @staticmethod
    def _why(e):
        if isinstance(e, httpx.HTTPStatusError):
            return str(e.response.status_code)
        return str(type(e).__name__ if not str(e) else e)[:40]

    async def embed_chunks(self, chunks):
        """-> {chunk_id: vector} or None when embeddings are unavailable."""
        if not self.api_key:
            self._warn("no API key")
            return None
        try:
            keys = [hash_key(self.model, c["text"]) for c in chunks]
            have = await self.store.get_many(keys) if self.store else {}
            todo = [(c, k) for c, k in zip(chunks, keys) if k not in have]
            fresh = []
            for i in range(0, len(todo), 100):
                part = todo[i:i + 100]
                vecs = await self._embed([c["text"] for c, _ in part], "RETRIEVAL_DOCUMENT")
                for (_, k), v in zip(part, vecs):
                    have[k] = v
                    fresh.append((k, v))
            if self.store and fresh:
                await self.store.put_many(fresh, self.model)
            return {c["id"]: have[k] for c, k in zip(chunks, keys)}
        except Exception as e:
            self._warn(self._why(e))
            return None

    async def embed_query(self, q):
        if not self.api_key:
            return None
        try:
            return (await self._embed([q], "RETRIEVAL_QUERY"))[0]
        except Exception as e:
            self._warn(self._why(e))
            return None
