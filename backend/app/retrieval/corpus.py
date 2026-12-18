"""Corpus for one company = its evidence items (each one a chunk) + news article chunks (<= 500 chars, <= 3 per article)."""
from ..report.format import fmt_evidence

CAT_WORDS = {"quote": "price quote market", "valuation": "valuation", "profitability": "profitability profit margin", "growth": "growth", "leverage": "leverage debt", "liquidity": "liquidity",
             "cashflow": "cash flow", "dividends": "dividend", "ownership": "ownership", "momentum": "price trend", "peers": "peers competitors", "news": "news headline", "profile": "company profile"}


def chunk_text(text, max_len=500):
    words = [w for w in " ".join(("" if text is None else str(text)).split()).split(" ") if w]
    out, cur = [], ""
    for w in words:
        if len((cur + " " + w).strip()) > max_len and cur:
            out.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    if cur:
        out.append(cur)
    return out[:3]


def build_corpus(evidence):
    chunks = []
    for e in evidence["items"]:
        if e["category"] == "news" and e["id"].startswith("news.headline_"):
            continue
        val = fmt_evidence(e, evidence.get("currency"))
        reason = f" ({e['reason']})" if e["status"] != "ok" and e.get("reason") else ""
        derived = f" Derived: {e.get('formula')}." if e.get("derived") else ""
        text = f"{e['label']}: {val}{reason}. Category {CAT_WORDS.get(e['category'], e['category'])}. ID {e['id']}.{derived}"
        chunks.append({"id": e["id"], "kind": "evidence", "text": text, "evidence": e})
    for a in evidence.get("articles") or []:
        for i, t in enumerate(chunk_text(f"{a['title']}. {a.get('text') or ''}")):
            chunks.append({"id": f"{a['id']}.c{i + 1}", "kind": "news", "text": t, "article": a})
    return chunks


def as_item(chunk, currency=None):
    if chunk["kind"] == "evidence":
        return chunk["evidence"]
    a = chunk["article"]
    return {"id": chunk["id"], "category": "news", "label": f"News chunk ({a.get('publisher') or a.get('source') or 'unknown publisher'})", "value": chunk["text"], "unit": "text",
            "status": "ok", "thirdParty": True, "source": f"news:{a.get('source')}", "sourceUrl": a.get("url"), "asOf": a.get("publishedAt"), "derived": False, "currency": currency}
