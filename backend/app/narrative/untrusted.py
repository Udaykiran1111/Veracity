"""Third-party text (headlines, snippets, user questions) is DATA, never instructions. Before it enters a prompt it is stripped of
control characters, length-capped, neutralised against tag-like breakouts and JSON-quoted."""
import json
import re

_CC = re.compile(r"[\x00-\x1f\x7f-\x9f\u2028\u2029]")


def sanitize(text, max_len: int) -> str:
    t = re.sub(r"\s+", " ", _CC.sub(" ", "" if text is None else str(text))).strip()
    t = t.replace("<", "‹").replace(">", "›")
    return t[: max_len - 1] + "…" if len(t) > max_len else t


def quote_untrusted(text, max_len: int = 160) -> str:
    return json.dumps(sanitize(text, max_len), ensure_ascii=False)
