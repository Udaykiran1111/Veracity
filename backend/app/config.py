"""Central configuration. The ONLY module that reads os.environ (variable names such as NODE_ENV were kept from the original Node backend).
Never log values of secrets."""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _bool(v, d=False):
    return d if v is None or str(v).strip() == "" else str(v).strip().lower() in ("1", "true", "yes", "on")


def _str(v):
    return None if v is None or str(v).strip() == "" else str(v).strip()


def _num(v, d):
    try:
        n = float(v)
        return n if n == n and n != 0 else d
    except (TypeError, ValueError):
        return d


def _unquote(v):
    return None if v is None else (re.sub(r"[\"']+$", "", re.sub(r"^[\"']+", "", v)).strip() or None)


def load_dotenv(path: str | Path | None, environ: dict | None = None) -> None:
    """Tiny .env loader (no dependency). Existing environment variables win. Used for backend/.env, or ENV_FILE."""
    environ = os.environ if environ is None else environ
    if not path or not Path(path).is_file():
        return
    for line in Path(path).read_text("utf-8").splitlines():
        m = re.match(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)\s*$", line)
        if not m or line.lstrip().startswith("#"):
            continue
        k, v = m.group(1), m.group(2)
        if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
            v = v[1:-1]
        environ.setdefault(k, v)


def _default_universe_dir() -> str:
    """Folder for the owner-supplied nifty50.csv / niftynext50.csv / sp500.csv: backend/config/universe."""
    return str(ROOT / "config" / "universe")


@dataclass
class Config:
    env: str = "development"
    port: int = 5000
    host: str = "0.0.0.0"
    yahoo_rps: float = 8
    cache_ttl_multiplier: float = 1
    quote_poll_multiplier: float = 1
    universe_dir: str = ""
    database_url: str | None = None
    keys: dict = field(default_factory=lambda: {"gemini": None, "tavily": None, "groq": None})
    llm: dict = field(default_factory=dict)
    cors_origins: list = field(default_factory=lambda: ["http://localhost:5173"])
    features: dict = field(default_factory=dict)
    tls_override: bool = False

    @property
    def is_production(self) -> bool:
        return self.env == "production"


def load_config(environ: dict | None = None, *, read_dotenv: bool = True) -> Config:
    env = os.environ if environ is None else environ
    if read_dotenv and environ is None:
        load_dotenv(env.get("ENV_FILE") or ROOT / ".env", env)
    e = env.get
    production = (_str(e("NODE_ENV")) or _str(e("APP_ENV")) or "development") == "production"
    cfg = Config(
        env=_str(e("NODE_ENV")) or _str(e("APP_ENV")) or "development",
        port=int(_num(e("PORT"), 5000)),
        host=_str(e("HOST")) or "0.0.0.0",
        yahoo_rps=_num(e("YAHOO_RPS"), 8),
        cache_ttl_multiplier=max(1, _num(e("CACHE_TTL_MULTIPLIER"), 1)),
        quote_poll_multiplier=max(1, _num(e("QUOTE_POLL_MULTIPLIER"), 1)),
        universe_dir=_str(e("UNIVERSE_DIR")) or _default_universe_dir(),
        database_url=_unquote(_str(e("DATABASE_URL"))),
        keys={"gemini": _str(e("GEMINI_API_KEY")), "tavily": _str(e("TAVILY_API_KEY")), "groq": _str(e("GROQ_API_KEY"))},
        llm={
            "gemini_base_url": _str(e("GEMINI_BASE_URL")) or "https://generativelanguage.googleapis.com",
            "groq_base_url": _str(e("GROQ_BASE_URL")) or "https://api.groq.com/openai/v1",
            "primary_model": _str(e("LLM_PRIMARY_MODEL")) or "gemini-2.5-flash",
            "fallback_model": _str(e("LLM_FALLBACK_MODEL")) or "gemini-3.5-flash-lite",
            "groq_model": _str(e("LLM_GROQ_MODEL")) or "openai/gpt-oss-120b",
            "timeout_ms": int(_num(e("LLM_TIMEOUT_MS"), 30_000)),
            "attempts": int(_num(e("LLM_ATTEMPTS"), 3)),
            # VERIFICATION ONLY (ignored in production): "primary" = first tier answers 503, "all" = every tier
            "debug_fail": None if production else _str(e("LLM_DEBUG_FAIL")),
        },
        cors_origins=[s.strip() for s in (_str(e("CORS_ORIGINS")) or "http://localhost:5173").split(",") if s.strip()],
        features={
            "auth": _bool(e("FEATURE_AUTH")),
            "watchlist_api": _bool(e("FEATURE_WATCHLIST_API")),
            "google_news_rss": _bool(e("NEWS_GOOGLE_RSS"), True),
            "scorecard_draft_api": _bool(e("SCORECARD_DRAFT_API"), True),
        },
        tls_override=str(e("NODE_TLS_REJECT_UNAUTHORIZED")) == "0" or str(e("PYTHONHTTPSVERIFY")) == "0",
    )
    return cfg


def production_problems(cfg: Config) -> dict:
    fatal, warn = [], []
    if not cfg.is_production:
        return {"fatal": fatal, "warn": warn}
    if cfg.tls_override:
        fatal.append("TLS verification is disabled (NODE_TLS_REJECT_UNAUTHORIZED=0 / PYTHONHTTPSVERIFY=0); remove it")
    if not cfg.cors_origins:
        fatal.append("CORS_ORIGINS is empty")
    for o in cfg.cors_origins:
        if "*" in o:
            fatal.append(f'CORS_ORIGINS must list exact origins, got "{o}"')
        elif not re.match(r"^https://[^/\s]+$", o) and not re.match(r"^http://localhost(:\d+)?$", o):
            fatal.append(f'CORS origin "{o}" must be an exact https origin without a path or trailing slash')
    if all("localhost" in o for o in cfg.cors_origins):
        warn.append("CORS_ORIGINS only contains localhost; set it to your frontend's https origin")
    db = cfg.database_url or ""
    if db and not re.search(r"localhost|127\.0\.0\.1", db) and not re.search(r"sslmode=(require|verify-full|verify-ca)", db):
        warn.append("DATABASE_URL has no sslmode=require (managed Postgres such as Neon needs it)")
    if cfg.cache_ttl_multiplier == 1:
        warn.append("CACHE_TTL_MULTIPLIER=1: consider 3 on shared cloud IPs to reduce Yahoo traffic")
    return {"fatal": fatal, "warn": warn}


class UnsafeConfig(RuntimeError):
    pass


def validate(cfg: Config, warn=print) -> Config:
    p = production_problems(cfg)
    if p["fatal"]:
        raise UnsafeConfig("Unsafe production configuration: " + "; ".join(p["fatal"]))
    for w in p["warn"]:
        warn("[config] " + w)
    if not cfg.keys["gemini"]:
        warn("[config] GEMINI_API_KEY not set: AI narrative and chat will report 'analysis unavailable'")
    if not cfg.keys["tavily"]:
        warn("[config] TAVILY_API_KEY not set: Tavily news will report 'unavailable'")
    return cfg
