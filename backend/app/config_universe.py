"""Loads index constituents from the official CSVs the owner drops into the universe folder (nifty50.csv, niftynext50.csv, sp500.csv).
Header names are matched case-insensitively; a missing/unreadable/empty file falls back to the bundled best-effort list (app/data/universes/*.json)
and logs a warning. Symbols are mapped to Yahoo's format (NSE: SYMBOL.NS; US: BRK.B -> BRK-B). Port of config/universeLoader.js."""
import csv
import io
import json
import re
from datetime import datetime, UTC
from pathlib import Path

from . import logger as log

DEFAULT_DIR = Path(__file__).resolve().parent.parent.parent / "backend" / "config" / "universe"
FALLBACK_DIR = Path(__file__).resolve().parent / "data" / "universes"
SPECS = [
    {"name": "nifty50", "file": "nifty50.csv", "region": "india", "suffix": ".NS", "expect": (45, 55), "description": "NIFTY 50 constituents (Yahoo .NS symbols)"},
    {"name": "niftynext50", "file": "niftynext50.csv", "region": "india", "suffix": ".NS", "expect": (45, 55), "description": "NIFTY NEXT 50 constituents (Yahoo .NS symbols)"},
    {"name": "sp500", "file": "sp500.csv", "region": "us", "suffix": "", "expect": (480, 510), "description": "S&P 500 constituents (Yahoo symbols)"},
]
SYMBOL_HEADERS = ["symbol", "ticker", "ticker symbol", "nse symbol", "code"]
SAFE = re.compile(r"^[A-Z0-9][A-Z0-9&-]{0,14}$")


def parse_csv(text):
    src = str(text or "").lstrip("\ufeff")
    rows = list(csv.reader(io.StringIO(src, newline="")))
    return [r for r in rows if any(x.strip() != "" for x in r)]


def symbols_from_csv(text, spec):
    rows = parse_csv(text)
    if len(rows) < 2:
        return {"symbols": [], "skipped": [], "error": "no data rows"}
    header = [h.strip().lower() for h in rows[0]]
    col = next((i for i, h in enumerate(header) if h in SYMBOL_HEADERS), -1)
    if col < 0:
        return {"symbols": [], "skipped": [], "error": f"no Symbol column (found: {' | '.join(header)[:100]})"}
    seen, symbols, skipped = set(), [], []
    for r in rows[1:]:
        s = (r[col] if col < len(r) else "").strip().upper()
        if not s:
            continue
        if spec["region"] == "us":
            s = s.replace(".", "-")
        s = re.sub(r"\.(NS|BO)$", "", s, flags=re.I)
        if not SAFE.match(s):
            skipped.append(s[:20])
            continue
        full = f"{s}{spec['suffix']}"
        if full not in seen:
            seen.add(full)
            symbols.append(full)
    return {"symbols": symbols, "skipped": skipped}


def load_universe_lists(directory=None, fallback=None, warn=None):
    directory = Path(directory) if directory else DEFAULT_DIR
    warn = warn or (lambda msg, **f: log.warn("universe.list_fallback", message=msg, **f))
    fb = fallback or (lambda n: json.loads((FALLBACK_DIR / f"{n}.json").read_text("utf-8")))
    out = []
    for spec in SPECS:
        f = directory / spec["file"]
        warnings = []

        def use_fallback(why, spec=spec, warnings=warnings):
            warn(f"{spec['file']}: {why}; using the bundled best-effort {spec['name']} list", file=spec["file"])
            j = fb(spec["name"])
            return {**j, "source": "fallback", "count": len(j["symbols"]), "warnings": [*warnings, why]}
        try:
            text = f.read_text("utf-8")
        except FileNotFoundError:
            out.append(use_fallback("file not found"))
            continue
        except OSError as e:
            out.append(use_fallback(f"unreadable ({e.__class__.__name__})"))
            continue
        try:
            parsed = symbols_from_csv(text, spec)
        except Exception as e:
            out.append(use_fallback(f"could not be parsed ({e})"))
            continue
        if parsed.get("error"):
            out.append(use_fallback(parsed["error"]))
            continue
        if parsed["skipped"]:
            warnings.append(f"skipped {len(parsed['skipped'])} unusable symbol(s): {', '.join(parsed['skipped'][:5])}")
            warn(f"{spec['file']}: {warnings[-1]}", file=spec["file"])
        lo, hi = spec["expect"]
        if not lo <= len(parsed["symbols"]) <= hi:
            warnings.append(f"has {len(parsed['symbols'])} symbols, expected {lo}-{hi}")
            warn(f"{spec['file']}: {warnings[-1]}. Check the file is the full constituent list.", file=spec["file"])
        try:
            mtime = datetime.fromtimestamp(f.stat().st_mtime, UTC).date().isoformat()
        except OSError:
            mtime = None
        out.append({"name": spec["name"], "description": spec["description"], "region": spec["region"], "symbols": parsed["symbols"], "lastReviewed": mtime, "source": "csv",
                    "file": spec["file"], "count": len(parsed["symbols"]), "warnings": warnings,
                    "reviewNote": f"Loaded from {spec['file']} (owner-supplied official list); date is the file's modified date."})
    return out
