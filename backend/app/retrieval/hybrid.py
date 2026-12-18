"""Hybrid retrieval: BM25 + (optional) cosine similarity, fused with Reciprocal Rank Fusion. Falls back to keyword-only."""
import re

from .bm25 import BM25
from .corpus import build_corpus
from .embeddings import cosine

# Dense hits count only when the best cosine is clearly above the noise floor (gibberish scored 0.70, off-topic 0.64, real questions 0.72-0.82
# in measurements on AAPL), and only within a window of the best.
RRF_K, TOP_COSINE_FLOOR, WINDOW = 60, 0.72, 0.08
NEWS_INTENT = re.compile(r"\b(news|headline|headlines|article|articles|reported|reports|media|press|latest)\b", re.I)


class Retriever:
    def __init__(self, embedder=None):
        self.embedder = embedder
        self.memo: dict = {}

    async def _prepare(self, evidence, key):
        if key in self.memo:
            return self.memo[key]
        chunks = build_corpus(evidence)
        entry = {"chunks": chunks, "bm25": BM25([{"id": c["id"], "text": c["text"]} for c in chunks]),
                 "vectors": await self.embedder.embed_chunks(chunks) if self.embedder else None}
        self.memo[key] = entry
        if len(self.memo) > 20:
            del self.memo[next(iter(self.memo))]
        return entry

    async def search(self, evidence, key, question, k=8):
        e = await self._prepare(evidence, key)
        chunks, bm25, vectors = e["chunks"], e["bm25"], e["vectors"]
        by_id = {c["id"]: c for c in chunks}
        kw = bm25.search(question, 20)
        dense, mode = [], "keyword"
        if vectors:
            qv = await self.embedder.embed_query(question)
            if qv:
                allr = sorted(({"id": c["id"], "score": cosine(qv, vectors[c["id"]])} for c in chunks), key=lambda r: -r["score"])
                dense = [x for x in allr if x["score"] >= allr[0]["score"] - WINDOW][:20] if allr and allr[0]["score"] >= TOP_COSINE_FLOOR else []
                mode = "hybrid"
        fused: dict = {}
        for i, r in enumerate(kw):
            fused[r["id"]] = fused.get(r["id"], 0) + 1 / (RRF_K + i + 1)
        for i, r in enumerate(dense):
            fused[r["id"]] = fused.get(r["id"], 0) + 1 / (RRF_K + i + 1)
        if NEWS_INTENT.search(question):
            news_kw = [r["id"] for r in kw if (by_id.get(r["id"]) or {}).get("kind") == "news"]
            news_ids = list(dict.fromkeys(news_kw + [c["id"] for c in chunks if c["kind"] == "news"]))[:3]
            for i, id_ in enumerate(news_ids):
                fused[id_] = max(fused.get(id_, 0), 1 / (RRF_K + i) + 0.001)
        top = sorted(fused.items(), key=lambda kv: -kv[1])[:k]
        kwmap = {x["id"]: x["score"] for x in reversed(kw)}
        dmap = {x["id"]: x["score"] for x in reversed(dense)}
        hits = [{"chunk": by_id[i], "score": s, "bm25": kwmap.get(i), "cosine": dmap.get(i)} for i, s in top]
        return {"hits": hits, "mode": mode, "corpusSize": len(chunks)}
