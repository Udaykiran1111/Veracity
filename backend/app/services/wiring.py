"""Builds the dependency graph (provider, caches, news, universe, evidence, research, retrieval, Ask AI). Tests pass fakes for the provider and the LLM chain."""
from ..cache import CacheService
from ..config import Config
from ..llm.chain import default_chain
from ..providers.yahoo.provider import YahooProvider
from ..providers.yahoo.client import YahooClient
from ..rag.ask import answer_question
from ..retrieval.embeddings import Embedder, VectorStore
from ..retrieval.hybrid import Retriever
from ..ttl import make_ttl
from .evidence_service import EvidenceService
from .market import MarketService
from .quote_hub import QuoteHub
from .research import ResearchService, evidence_hash
from .stock_data import StockData
from .tavily import Tavily
from .universe import UniverseService


class Services:
    def __init__(self, cfg: Config, provider=None, chain=None, cache=None, tavily=None, universe=None, fetch=None, hub=None, embedder=None, db_pool=None):
        self.cfg = cfg
        self.cache = cache or CacheService()
        self.ttl = make_ttl(cfg.cache_ttl_multiplier)
        self.provider = provider or YahooProvider(YahooClient(rps=cfg.yahoo_rps))
        self.tavily = tavily or Tavily(cfg.keys["tavily"])
        self.universe = universe or UniverseService(self.provider, universe_dir=cfg.universe_dir)
        kw = {"fetch": fetch} if fetch else {}
        self.stock_data = StockData(self.provider, self.tavily, self.cache, self.ttl, self.universe, google_enabled=cfg.features["google_news_rss"], **kw)
        self.market = MarketService(self.provider, self.cache, self.ttl)
        self.chain = chain or default_chain(cfg)
        self.evidence_service = EvidenceService(self.provider, self.stock_data, self.cache, self.ttl)
        self.research = ResearchService(self.evidence_service, self.chain, self.cache, self.ttl)
        self.embedder = embedder if embedder is not None else Embedder(cfg.keys["gemini"], cfg.llm["gemini_base_url"], store=VectorStore(db_pool))
        self.retriever = Retriever(self.embedder)
        self.hub = hub or QuoteHub(self.provider, poll_multiplier=cfg.quote_poll_multiplier)

    async def evidence(self, symbol):
        return await self.evidence_service.collect(symbol)

    async def analyze(self, symbol, narrative=False, include_scorecard=True):
        from ..narrative.generate import generate_narrative
        from ..scorecard.scorecard import evaluate
        evidence = await self.evidence_service.collect(symbol)
        out = {"symbol": evidence["symbol"], "generatedAt": evidence["generatedAt"], "evidence": evidence}
        if include_scorecard:
            out["scorecard"] = evaluate(evidence)
        if narrative:
            out["narrative"] = await generate_narrative(self.chain, evidence)
        return out

    async def ask(self, symbol, question, signal=None):
        evidence = await self.evidence_service.collect(symbol)
        return await answer_question(self.chain, self.retriever, evidence, f"{symbol.upper()}:{evidence_hash(evidence)}", question, signal)
