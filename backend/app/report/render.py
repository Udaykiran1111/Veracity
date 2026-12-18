"""Report renderer: one section model -> Markdown and print-ready HTML (A4, terminal typography, fonts embedded).
Every number printed comes from the evidence / scorecard objects. Port of backend/src/report/render.js (same text, same CSS)."""
import base64
import json
import re
from pathlib import Path

from ..scorecard.scorecard import DEFAULT_RULES as RULES
from ..util import js_num_str, js_round
from .format import fmt_evidence

DISCLAIMER = ('VERACITY is decision-support research, not financial advice, and makes no price predictions. Data comes from Yahoo Finance (unofficial, may be delayed) and public web sources; '
              'missing data is shown as "Data unavailable" and never estimated. The rule-based score describes historical data only.')
CAT_TITLE = {"quote": "Quote", "valuation": "Valuation", "profitability": "Profitability", "growth": "Growth", "leverage": "Leverage", "liquidity": "Liquidity", "cashflow": "Cash flow",
             "dividends": "Dividends", "ownership": "Ownership", "momentum": "Price trend (descriptive: describes the past trend, not a forecast)", "peers": "Peers", "profile": "Profile"}
FONT_DIR = Path(__file__).resolve().parent.parent.parent / "assets" / "fonts"


def js_json(v) -> str:
    """JSON.stringify (compact, JS number formatting)."""
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return js_num_str(v) if v == v and v not in (float("inf"), float("-inf")) else "null"
    if isinstance(v, str):
        return json.dumps(v, ensure_ascii=False)
    if isinstance(v, (list, tuple)):
        return "[" + ",".join(js_json(x) for x in v) + "]"
    return "{" + ",".join(json.dumps(str(k), ensure_ascii=False) + ":" + js_json(x) for k, x in v.items()) + "}"


def S(v):
    """Template-literal interpolation of a JS value."""
    return "null" if v is None else js_num_str(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else str(v)


def cat_label(c):
    return (RULES.get("categoryLabels") or {}).get(c) or c


def sig(r):
    return r["band"].replace("_", " ", 1) if r["signal"] is None else "+1" if r["signal"] > 0 else "-1" if r["signal"] < 0 else "0"


def day(iso):
    return str(iso)[:10] if iso else "-"


_ESC = {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}


def esc(s):
    return re.sub(r'[&<>"]', lambda m: _ESC[m.group(0)], "" if s is None else str(s))


def md(s):
    return ("" if s is None else str(s)).replace("|", "\\|").replace("\n", " ")


def model(result):
    ev, sc, nar = result["evidence"], result["scorecard"], result["narrative"]
    cur = ev.get("currency")

    def f(e):
        return fmt_evidence(e, cur)
    by = {i["id"]: i for i in ev["items"]}
    metric_cats = ["quote", "valuation", "profitability", "growth", "leverage", "liquidity", "cashflow", "dividends", "ownership", "momentum"]
    tables = []
    for c in metric_cats:
        rows = [{"label": i["label"], "value": f(i), "source": "derived" if i["derived"] else i["source"], "asOf": day(i.get("asOf")), "id": i["id"], "derived": i["derived"],
                 "note": (i.get("reason") or "") if i["status"] != "ok" else ""} for i in ev["items"] if i["category"] == c]
        if rows:
            tables.append({"title": CAT_TITLE[c], "rows": rows})
    news = []
    for i in ev["items"]:
        if i["category"] == "news" and i["id"].startswith("news.headline_"):
            m = re.search(r"\((.*)\)$", i["label"])
            news.append({"title": i["value"], "url": i["sourceUrl"], "date": day(i.get("asOf")), "publisher": (m.group(1) if m else "") or "", "id": i["id"]})
    peers = [{"label": e["label"], "value": f(e), "id": e["id"]} for e in (by.get(x) for x in ["peers.count", "peers.match_level", "peers.list", "peers.median_pe"]) if e]
    caveats = list(sc.get("caveats") or []) + list(sc.get("notes") or [])
    if ev.get("isBank"):
        caveats.append("Bank / insurer: EBITDA, debt and liquidity rules do not apply and were removed.")
    if ev.get("currency") and ev.get("financialCurrency") and ev["currency"] != ev["financialCurrency"]:
        caveats.append(f"Statements are in {ev['financialCurrency']}; the share price is in {ev['currency']}. Nothing is converted.")
    negatives = [f"{r['id']} {r['label']}: {f({**by[r['evidenceIds'][0]], 'value': r['value'], 'status': 'ok'})} (signal -1)" for r in sc["rules"] if r["signal"] is not None and r["signal"] < 0]
    gaps = [i["label"] for i in ev["items"] if i["status"] == "unavailable"]
    return {"result": result, "ev": ev, "sc": sc, "nar": nar, "f": f, "tables": tables, "news": news, "peers": peers, "caveats": caveats, "negatives": negatives, "gaps": gaps, "by": by, "cur": cur}


def _val(m, r):
    return "-" if r["value"] is None else m["f"]({**m["by"][r["evidenceIds"][0]], "value": r["value"], "status": "ok"})


def render_markdown(result) -> str:
    m = model(result)
    ev, sc, nar = m["ev"], m["sc"], m["nar"]
    V = RULES["verdict"]
    cur_line = f"Currency: {ev.get('currency') or 'n/a'}" + (f" (statements in {ev['financialCurrency']})" if ev.get("financialCurrency") and ev["financialCurrency"] != ev.get("currency") else "")
    L = [f"# VERACITY research report: {result['symbol']}", "", f"Generated at: {result['generatedAt']} (UTC)  ", cur_line, "", f"> {DISCLAIMER}", "", "## 1. Summary", ""]
    if nar["status"] == "unavailable":
        L += [f"Narrative unavailable. {nar.get('reason') or ''} The rule-based result below is unaffected.", ""]
    else:
        L += ["*AI-written, grounded in evidence. Each statement lists the evidence IDs it relies on (see the appendix).*", ""]
        L += [f"- {c['text']} [{', '.join(c['evidenceIds'])}]" for c in nar["claims"]]
        L.append("")
    conf = sc["confidence"]
    L += ["## 2. Verdict and rules", "", f"**{sc['verdict']}**: {sc.get('subtitle') or 'Rule-based score on historical data'}.", "",
          f"Score {'n/a' if sc['score'] is None else S(sc['score'])} (BUY >= {S(V['buyAtLeast'])}, AVOID <= {S(V['avoidAtMost'])}). Confidence {'n/a' if conf['value'] is None else S(conf['value'])} "
          f"({conf['label']}) = completeness {S(conf['completeness'])} x agreement {S(conf['agreement'])}. Scorecard version {sc['version']}.", "",
          "| Category | Weight | Score |", "|---|---|---|"]
    for c, v in sc["categories"].items():
        L.append(f"| {cat_label(c)} | {js_round(v['weight'] * 100)}% | {'n/a' if v['score'] is None else S(v['score'])} |")
    L += ["", "| Rule | Value | Signal | Evidence |", "|---|---|---|---|"]
    for r in sc["rules"]:
        L.append(f"| {r['id']} {md(r['label'])} | {_val(m, r)} | {sig(r)} | {', '.join(r['evidenceIds'])} |")
    L += ["", "## 3. Key metrics", ""]
    for t in m["tables"]:
        L += [f"### {t['title']}", "", "| Metric | Value | Source | As of |", "|---|---|---|---|"]
        L += [f"| {md(r['label'])}{' (derived)' if r['derived'] else ''} | {r['value']} | {md(r['source'])} | {r['asOf']} |" for r in t["rows"]]
        L.append("")
    L += ["## 4. News", "", "Third-party headlines; VERACITY does not endorse or verify them.", ""]
    if not m["news"]:
        L.append("No news available.")
    L += [f"- [{md(n['title'])}]({n['url']}) ({n['publisher']}, {n['date']})" for n in m["news"]]
    L += ["", "## 5. Risks and caveats", ""]
    if not m["caveats"] and not m["negatives"]:
        L.append("No caveats were raised by the rules.")
    L += [f"- {c}" for c in m["caveats"]] + [f"- Negative signal: {c}" for c in m["negatives"]]
    if m["gaps"]:
        L.append(f"- Data unavailable for: {'; '.join(m['gaps'])}.")
    L += ["", "## 6. Peers", ""] + [f"- {p['label']}: {p['value']}" for p in m["peers"]] + ["", "## 7. Evidence appendix", "", "| ID | Value | Status | Source | As of | Derivation |", "|---|---|---|---|---|---|"]
    for i in ev["items"]:
        deriv = md(f"{S(i.get('formula'))}; inputs {js_json(i.get('inputs'))}") if i["derived"] else ""
        L.append(f"| {i['id']} | {md(m['f'](i))} | {i['status']} | {md('derived' if i['derived'] else i['source'])} | {day(i.get('asOf'))} | {deriv} |")
    L += ["", "---", "", DISCLAIMER, "", f"Generated at {result['generatedAt']}."]
    return "\n".join(L)


_FONT_CSS = None


def font_css() -> str:
    global _FONT_CSS
    if _FONT_CSS is not None:
        return _FONT_CSS

    def face(family, weight, file):
        try:
            b64 = base64.b64encode((FONT_DIR / file).read_bytes()).decode()
        except OSError:
            return ""
        return f'@font-face{{font-family:"{family}";font-weight:{weight};src:url(data:font/woff2;base64,{b64}) format("woff2");}}'
    _FONT_CSS = "\n".join([face("IBM Plex Mono", 400, "ibm-plex-mono-latin-400-normal.woff2"), face("IBM Plex Mono", 600, "ibm-plex-mono-latin-600-normal.woff2"),
                           face("IBM Plex Sans", 400, "ibm-plex-sans-latin-400-normal.woff2"), face("IBM Plex Sans Condensed", 400, "ibm-plex-sans-condensed-latin-400-normal.woff2"),
                           face("IBM Plex Sans Condensed", 600, "ibm-plex-sans-condensed-latin-600-normal.woff2")])
    return _FONT_CSS


CSS = """
@page { size: A4; margin: 14mm 12mm 16mm; }
*{box-sizing:border-box} body{margin:0;background:#fff;color:#111;font:10.5pt/1.45 "IBM Plex Sans",system-ui,sans-serif}
.wrap{max-width:190mm;margin:0 auto;padding:8mm 0}
h1,h2,h3{font-family:"IBM Plex Sans Condensed",system-ui,sans-serif;margin:0}
h1{font-size:19pt;letter-spacing:.04em;text-transform:uppercase;border-bottom:2px solid #b36b00;padding-bottom:3mm}
h2{font-size:11pt;letter-spacing:.1em;text-transform:uppercase;margin:7mm 0 2mm;border-bottom:1px solid #bbb;padding-bottom:1mm;break-after:avoid}
h3{font-size:9.5pt;letter-spacing:.08em;text-transform:uppercase;margin:4mm 0 1mm;color:#444;break-after:avoid}
table{width:100%;border-collapse:collapse;font-size:8.6pt;margin:1mm 0 3mm} th{font-family:"IBM Plex Sans Condensed",sans-serif;text-transform:uppercase;letter-spacing:.05em;font-size:7.6pt;text-align:left;background:#f1f1f1}
th,td{border:1px solid #ccc;padding:1.1mm 1.8mm;vertical-align:top} td.n,td.id{font-family:"IBM Plex Mono",ui-monospace,monospace;font-variant-numeric:tabular-nums} td.n{text-align:right;white-space:nowrap}
td.id{font-size:7.4pt;word-break:break-all} tr{break-inside:avoid}
.verdict{display:inline-block;border:2px solid #111;padding:2mm 5mm;font:700 17pt "IBM Plex Sans Condensed",sans-serif;letter-spacing:.12em}
.meta{font-family:"IBM Plex Mono",monospace;font-size:8.5pt;color:#444} .disc{border:1px solid #b36b00;background:#fff8ec;padding:2.5mm 3mm;font-size:8.6pt;margin:3mm 0}
.claims li{margin:1.5mm 0} .ids{font-family:"IBM Plex Mono",monospace;font-size:7.4pt;color:#555} a{color:#0b4fb3;word-break:break-all}
footer{margin-top:8mm;border-top:1px solid #bbb;padding-top:2mm;font-size:8.4pt;color:#444}
@media print{.noprint{display:none} body{-webkit-print-color-adjust:exact;print-color-adjust:exact}}"""


def render_html(result) -> str:
    m = model(result)
    ev, sc, nar = m["ev"], m["sc"], m["nar"]
    V = RULES["verdict"]

    def t(rows, head):
        return f"<table><thead><tr>{''.join(f'<th>{h}</th>' for h in head)}</tr></thead><tbody>{''.join(rows)}</tbody></table>"

    def td(v, cls=""):
        return f"<td{f' class={chr(34)}{cls}{chr(34)}' if cls else ''}>{esc(v if v is None or isinstance(v, str) else S(v))}</td>"
    conf = sc["confidence"]
    h = []
    fin = f" (statements in {esc(ev['financialCurrency'])})" if ev.get("financialCurrency") and ev["financialCurrency"] != ev.get("currency") else ""
    h.append(f'<h1>VERACITY research report: {esc(result["symbol"])}</h1><p class="meta">Generated at {esc(result["generatedAt"])} (UTC) · Currency {esc(ev.get("currency") or "n/a")}{fin}</p><p class="disc">{esc(DISCLAIMER)}</p>')
    h.append("<h2>1. Summary</h2>")
    if nar["status"] == "unavailable":
        h.append(f"<p>Narrative unavailable. {esc(nar.get('reason') or '')} The rule-based result below is unaffected.</p>")
    else:
        items = "".join(f'<li>{esc(c["text"])} <span class="ids">[{esc(", ".join(c["evidenceIds"]))}]</span></li>' for c in nar["claims"])
        h.append(f'<p><em>AI-written, grounded in evidence. Each statement lists the evidence IDs it relies on (see the appendix).</em></p><ul class="claims">{items}</ul>')
    h.append(f'<h2>2. Verdict and rules</h2><p><span class="verdict">{esc(sc["verdict"])}</span></p><p>{esc(sc.get("subtitle") or "Rule-based score on historical data")}. '
             f'Score <b class="meta">{"n/a" if sc["score"] is None else S(sc["score"])}</b> (BUY &ge; {S(V["buyAtLeast"])}, AVOID &le; {S(V["avoidAtMost"])}). '
             f'Confidence <b class="meta">{"n/a" if conf["value"] is None else S(conf["value"])}</b> ({esc(conf["label"])}) = completeness <span class="meta">{S(conf["completeness"])}</span> '
             f'&times; agreement <span class="meta">{S(conf["agreement"])}</span>. Scorecard version {esc(sc["version"])}.</p>')
    h.append(t([f"<tr>{td(cat_label(c))}{td(f'{js_round(v['weight'] * 100)}%', 'n')}{td('n/a' if v['score'] is None else S(v['score']), 'n')}</tr>" for c, v in sc["categories"].items()], ["Category", "Weight", "Score"]))
    h.append(t([f"<tr>{td(r['id'] + ' ' + r['label'])}{td(_val(m, r), 'n')}{td(sig(r), 'n')}{td(', '.join(r['evidenceIds']), 'id')}</tr>" for r in sc["rules"]], ["Rule", "Value", "Signal", "Evidence"]))
    h.append("<h2>3. Key metrics</h2>")
    for tb in m["tables"]:
        h.append(f"<h3>{esc(tb['title'])}</h3>" + t([f"<tr>{td(r['label'] + (' (derived)' if r['derived'] else ''))}{td(r['value'], 'n')}{td(r['source'])}{td(r['asOf'], 'n')}</tr>" for r in tb["rows"]], ["Metric", "Value", "Source", "As of"]))
    news_html = ("<ul>" + "".join(f'<li><a href="{esc(n["url"])}">{esc(n["title"])}</a> <span class="meta">({esc(n["publisher"])}, {esc(n["date"])})</span></li>' for n in m["news"]) + "</ul>") if m["news"] else "<p>No news available.</p>"
    h.append(f"<h2>4. News</h2><p>Third-party headlines; VERACITY does not endorse or verify them.</p>{news_html}")
    cav = m["caveats"] + [f"Negative signal: {x}" for x in m["negatives"]] + ([f"Data unavailable for: {'; '.join(m['gaps'])}."] if m["gaps"] else [])
    h.append("<h2>5. Risks and caveats</h2><ul>" + ("".join(f"<li>{esc(c)}</li>" for c in cav) or "<li>No caveats were raised by the rules.</li>") + "</ul>")
    h.append("<h2>6. Peers</h2><ul>" + "".join(f"<li>{esc(p['label'])}: {esc(p['value'])}</li>" for p in m["peers"]) + "</ul>")
    rows = []
    for i in ev["items"]:
        deriv = f"{S(i.get('formula'))}; inputs {js_json(i.get('inputs'))}" if i["derived"] else ""
        rows.append(f"<tr>{td(i['id'], 'id')}{td(m['f'](i), 'n')}{td(i['status'])}{td('derived' if i['derived'] else i['source'])}{td(day(i.get('asOf')), 'n')}{td(deriv)}</tr>")
    h.append("<h2>7. Evidence appendix</h2>" + t(rows, ["ID", "Value", "Status", "Source", "As of", "Derivation"]))
    h.append(f'<footer><p>{esc(DISCLAIMER)}</p><p class="meta">Generated at {esc(result["generatedAt"])}.</p></footer>')
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>VERACITY report {esc(result["symbol"])}</title><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<style>{font_css()}{CSS}</style></head><body><div class="wrap">{chr(10).join(h)}</div></body></html>')
