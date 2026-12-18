"""Crude, deterministic headline tone (keyword counts). Event words only; headlines quoting third-party forecasts are ignored."""
import re

POSITIVE = re.compile(r"\b(beats?|beat estimates|record (?:revenue|profit|sales|high)|surges?|soars?|jumps?|rall(?:y|ies)|rises?|gains?|profit (?:rises|jumps|grows)|raises? dividend|dividend hike|buyback|wins? (?:order|contract|deal)|approval|approved|expands?|growth|strong (?:results|earnings|demand|sales))\b", re.I)
NEGATIVE = re.compile(r"\b(misses?|missed estimates|plunges?|slumps?|tumbles?|falls?|drops?|sinks?|declines?|loss(?:es)?|lawsuit|sued|probe|investigation|fraud|recall|layoffs?|job cuts|default|bankruptcy|downgraded to junk|penalty|fine[sd]?|halts?|weak (?:results|earnings|demand|sales)|cuts? (?:guidance|outlook|dividend))\b", re.I)
FORECAST = re.compile(r"\b(price target|target price|forecasts?|predicts?|projected?|could (?:reach|hit|soar|fall)|will (?:reach|hit|rise|fall)|expected to (?:reach|hit|rise|fall)|upside|downside to)\b", re.I)


def tone(titles):
    pos = neg = neutral = ignored = 0
    for t in titles:
        s = "" if t is None else str(t)
        if FORECAST.search(s):
            ignored += 1
            continue
        p, n = bool(POSITIVE.search(s)), bool(NEGATIVE.search(s))
        if p and not n:
            pos += 1
        elif n and not p:
            neg += 1
        else:
            neutral += 1
    counted = pos + neg + neutral
    return {"pos": pos, "neg": neg, "neutral": neutral, "ignored": ignored, "counted": counted, "score": (pos - neg) / counted if counted else None}
