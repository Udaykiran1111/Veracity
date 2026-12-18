"""Safe RSS 2.0 item extractor on the stdlib XML parser. Only <item> blocks are read; only title/link/pubDate/source are extracted;
tags are stripped. Input is capped, no HTML is ever returned and non-http(s) links are dropped."""
import re
import xml.etree.ElementTree as ET
from datetime import UTC
from email.utils import parsedate_to_datetime

from .util import iso_ms

MAX_BYTES = 2_000_000
_ENT = {"amp": "&", "lt": "<", "gt": ">", "quot": '"', "apos": "'", "nbsp": " "}
_CDATA = re.compile(r"<!\[CDATA\[([\s\S]*?)\]\]>")


def _safe_char(c):
    return chr(c) if 31 < c < 0x10FFFF and not 0xD800 <= c <= 0xDFFF else ""


def decode(s):
    """HTML entity decoder (named: amp lt gt quot apos nbsp; numeric; control chars and surrogates dropped)."""
    s = re.sub(r"&#x([0-9a-f]+);", lambda m: _safe_char(int(m.group(1), 16)), str(s), flags=re.I)
    s = re.sub(r"&#(\d+);", lambda m: _safe_char(int(m.group(1))), s)
    return re.sub(r"&([a-z]+);", lambda m: _ENT.get(m.group(1).lower(), m.group(0)), s, flags=re.I)


def _cdata_to_text(m):
    """CDATA content is taken verbatim by XML parsers; entities are decoded and tags stripped inside it, so do that and re-escape it as plain XML text."""
    inner = decode(re.sub(r"<[^>]*>", " ", m.group(1)))
    return inner.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _text(el):
    if el is None or el.text is None:
        return None
    s = re.sub(r"\s+", " ", re.sub(r"<[^>]*>", " ", el.text)).strip()
    return s or None


def _date_ms(s):
    if not s:
        return None
    try:
        dt = parsedate_to_datetime(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        return dt.timestamp() * 1000
    except (TypeError, ValueError):
        return None


def parse_rss(xml, max_items=100):
    if not isinstance(xml, str) or "<item" not in xml:
        return []
    try:
        root = ET.fromstring(_CDATA.sub(_cdata_to_text, xml[:MAX_BYTES]).encode("utf-8", "ignore"))
    except ET.ParseError:
        return []
    items = []
    for it in root.iter("item"):
        if len(items) >= max_items:
            break
        link = _text(it.find("link"))
        if link and not re.match(r"^https?://", link, re.I):
            continue
        source = _text(it.find("source"))
        title = _text(it.find("title"))
        if title and source and title.endswith(" - " + source):
            title = title[: -(len(source) + 3)].strip()
        t = _date_ms(_text(it.find("pubDate")))
        if not title or not link:
            continue
        items.append({"title": title, "link": link, "publisher": source, "publishedAt": iso_ms(t) if t is not None else None})
    return items
