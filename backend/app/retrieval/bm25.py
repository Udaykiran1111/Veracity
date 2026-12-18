"""In-house BM25 (no dependency). Tokeniser: lowercase alphanumerics, small stop list, light suffix stemming, finance synonyms."""
import math
import re

STOP = set("a an the of and or to in on for is are was were be been it its this that these those with as at by from what which who how much many does do did has have had about tell me please can could would should you your i we our their there than then into over under per vs".split(" "))
SYN = {
    "profit": ["income", "margin", "earnings"], "earnings": ["income", "eps", "profit"], "eps": ["earnings", "per", "share"], "debt": ["leverage", "borrowing", "debt"], "leverage": ["debt"],
    "cash": ["cashflow", "liquidity", "fcf"], "fcf": ["free", "cash", "flow"], "valuation": ["pe", "price", "book", "multiple"], "expensive": ["pe", "valuation", "multiple"], "cheap": ["pe", "valuation"],
    "growth": ["revenue", "yoy", "cagr"], "sales": ["revenue"], "revenue": ["sales"], "dividend": ["yield", "payout"], "owners": ["ownership", "institutions", "insiders"], "ownership": ["institutions", "insiders"],
    "competitors": ["peers", "peer"], "rivals": ["peers"], "peers": ["peer", "competitors"], "news": ["headline", "article"], "headlines": ["headline", "news"], "trend": ["momentum", "sma", "return", "average"],
    "momentum": ["trend", "sma", "return"], "risk": ["caveat", "leverage", "volatility", "beta"], "size": ["market", "cap", "capitalisation"], "employees": ["employee", "full-time"], "liquid": ["current", "quick", "liquidity"],
}
_TOKEN = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
_SUFFIX = re.compile(r"(ing|ed|es|s)$")


def stem(w):
    return _SUFFIX.sub("", w, count=1) if len(w) > 4 else w


def tokenize(text, expand=False):
    raw = _TOKEN.findall(("" if text is None else str(text)).lower().replace("_", " ").replace(".", " "))
    out = []
    for w in raw:
        if w in STOP:
            continue
        out.append(stem(w))
        if expand and w in SYN:
            out.extend(stem(x) for x in SYN[w])
    return out


class BM25:
    def __init__(self, docs, k1=1.5, b=0.75):
        self.k1, self.b, self.docs = k1, b, docs
        self.tf = []
        for d in docs:
            m = {}
            for t in tokenize(d["text"]):
                m[t] = m.get(t, 0) + 1
            self.tf.append(m)
        self.len = [sum(m.values()) for m in self.tf]
        self.avg = (sum(self.len) / (len(docs) or 1)) or 1
        self.df = {}
        for m in self.tf:
            for t in m:
                self.df[t] = self.df.get(t, 0) + 1

    def search(self, query, k=10):
        q = list(dict.fromkeys(tokenize(query, expand=True)))
        n = len(self.docs)
        res = []
        for i, d in enumerate(self.docs):
            s = 0.0
            for t in q:
                f = self.tf[i].get(t)
                if not f:
                    continue
                idf = math.log(1 + (n - self.df[t] + 0.5) / (self.df[t] + 0.5))
                s += idf * (f * (self.k1 + 1)) / (f + self.k1 * (1 - self.b + self.b * self.len[i] / self.avg))
            if s > 0:
                res.append({"id": d["id"], "score": s})
        res.sort(key=lambda r: -r["score"])
        return res[:k]
