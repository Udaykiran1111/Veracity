import { describe, expect, it } from "vitest";
import { renderToStaticMarkup as html } from "react-dom/server";
import VerdictBadge from "../research/VerdictBadge";
import FreshnessBadge from "../common/FreshnessBadge";
import Metric from "../common/Metric";
import EvidenceDrawer from "../evidence/EvidenceDrawer";
import RecommendationPanel from "../research/RecommendationPanel";
import { formatEvidence, fromMetric } from "../../lib/evidence";

describe("VerdictBadge", () => {
    it.each([["BUY", "▲"], ["HOLD", "◆"], ["AVOID", "▼"], ["INSUFFICIENT DATA", "?"]])("%s shows text and symbol (never colour alone)", (v, sym) => {
        const out = html(<VerdictBadge verdict={v} />);
        expect(out).toContain(v); expect(out).toContain(sym); expect(out).toContain(`aria-label="Verdict: ${v}"`);
    });
    it("unknown verdict falls back to a neutral badge", () => expect(html(<VerdictBadge verdict={undefined} />)).toContain("Verdict: unavailable"));
});

describe("FreshnessBadge", () => {
    const q = { freshness: "live", label: "Live", quoteTime: "2026-12-11T18:49:00Z", timezone: "America/New_York", timezoneShort: "EST" };
    it("live: label and exchange time with abbreviation", () => { const o = html(<FreshnessBadge quote={q} />); expect(o).toContain("Live"); expect(o).toContain("1:49 PM ET"); });
    it("delayed and closed use their own labels", () => {
        expect(html(<FreshnessBadge quote={{ ...q, freshness: "delayed", label: "Delayed (15 min)" }} />)).toContain("Delayed (15 min)");
        expect(html(<FreshnessBadge quote={{ ...q, freshness: "closed", label: "Closed" }} />)).toContain("Closed");
    });
    it("stale quotes say the data may be outdated", () => expect(html(<FreshnessBadge quote={{ ...q, stale: true }} />)).toContain("Data may be outdated"));
    it("unavailable quote and IST zone", () => {
        expect(html(<FreshnessBadge quote={{ unavailable: true }} />)).toContain("Quote unavailable");
        expect(html(<FreshnessBadge quote={{ ...q, quoteTime: "2026-12-11T10:09:06Z", timezone: "Asia/Kolkata", timezoneShort: "IST" }} />)).toContain("3:39 PM IST");
    });
});

describe("Metric", () => {
    it("null renders an em dash and 'Data unavailable' for screen readers, never 0", () => {
        const o = html(<Metric label="P/E" metric={{ value: null, unit: "ratio" }} />);
        expect(o).toContain("—"); expect(o).toContain("Data unavailable"); expect(o).not.toMatch(/>0(\.00)?</);
    });
    it("derived metrics carry the ƒ derived chip with the formula", () => {
        const o = html(<Metric label="EPS" metric={{ value: 6.3, unit: "currency", currency: "INR", derived: true, formula: "net income / shares" }} />);
        expect(o).toContain("ƒ derived"); expect(o).toContain("net income / shares"); expect(o).toContain("₹6.30");
    });
    it("large INR amounts are compact in Indian units; display overrides (N/M)", () => {
        expect(html(<Metric label="Cap" metric={{ value: 98208e7, unit: "currency", currency: "INR" }} />)).toContain("₹98,208 Cr");
        expect(html(<Metric label="P/E" metric={{ value: null, unit: "ratio" }} display="N/M (negative earnings)" />)).toContain("N/M (negative earnings)");
    });
    it("is a button that opens the evidence drawer (has dialog semantics)", () => expect(html(<Metric label="X" metric={{ value: 1, unit: "number" }} />)).toContain('aria-haspopup="dialog"'));
});

describe("evidence formatting + drawer", () => {
    const derived = { id: "growth.revenue_yoy", label: "Revenue growth", value: 15.06, unit: "percent", status: "ok", source: "derived", sourceUrl: "https://finance.yahoo.com/quote/AAPL/financials", asOf: "2026-09-30", fetchedAt: "2026-12-11T20:00:00.000Z", provider: "yahoo", derived: true, formula: "(a/b-1)*100", inputs: { latest: 100, previous: 87 } };
    it("formatEvidence by unit and status", () => {
        expect(formatEvidence(derived)).toBe("15.06%");
        expect(formatEvidence({ unit: "ratio", value: 1.095, status: "ok" })).toBe("1.10x");
        expect(formatEvidence({ unit: "currency", currency: "USD", value: 4.9e12, status: "ok" })).toBe("$4.90T");
        expect(formatEvidence({ status: "not_meaningful", value: null })).toBe("Not meaningful");
        expect(formatEvidence({ status: "ok", value: null, unit: "number" })).toBe("Data unavailable");
    });
    it("fromMetric keeps source, derivation and builds a Yahoo link from the symbol", () => {
        const it2 = fromMetric("Market cap", { value: 1, unit: "currency", source: "yahoo.quote", asOf: "x" }, { symbol: "AAPL", fetchedAt: "t", provider: "yahoo", currency: "USD" });
        expect(it2.sourceUrl).toBe("https://finance.yahoo.com/quote/AAPL/key-statistics"); expect(it2.currency).toBe("USD"); expect(it2.status).toBe("ok");
        expect(fromMetric("P/E", { value: null }, {}).status).toBe("unavailable");
    });
    it("drawer renders nothing when closed; open shows value, status, source link, provider, asOf, fetchedAt, formula and inputs", () => {
        expect(html(<EvidenceDrawer item={null} onClose={() => {}} />)).toBe("");
        const o = html(<EvidenceDrawer item={derived} onClose={() => {}} />);
        for (const s of ["15.06%", "Revenue growth", "https://finance.yahoo.com/quote/AAPL/financials", "yahoo", "2026-09-30", "Dec 11, 8:00 PM UTC", "(a/b-1)*100", "latest", "87", "role=\"dialog\"", "aria-modal=\"true\""]) expect(o).toContain(s);
    });
    it("drawer explains unavailable items with their reason and never links a non-https source", () => {
        const o = html(<EvidenceDrawer item={{ id: "x.y", label: "Interest coverage", value: null, unit: "ratio", status: "unavailable", reason: "Interest expense not provided", source: "derived", sourceUrl: "javascript:alert(1)" }} onClose={() => {}} />);
        expect(o).toContain("Data unavailable"); expect(o).toContain("Interest expense not provided"); expect(o).not.toContain("javascript:");
    });
});

describe("RecommendationPanel", () => {
    const cats = Object.fromEntries(["valuation", "profitability", "growth", "cashflow", "leverage", "liquidity", "momentum", "news"].map((c, i) => [c, { weight: 0.1, score: i === 7 ? null : (i % 2 ? -0.5 : 0.5) }]));
    const result = {
        evidence: { items: [{ id: "profitability.net_margin", label: "Net margin", value: 26, unit: "percent", status: "ok" }], isBank: true, currency: "INR", financialCurrency: "USD" },
        scorecard: { verdict: "HOLD", score: 0.1, subtitle: "Rule-based score on historical data", confidence: { value: 0.5, label: "Medium", completeness: 0.8, agreement: 0.62 }, categories: cats, caveats: ["Discontinued operations"], notes: [], rules: [{ id: "P1", label: "Net margin", evidenceIds: ["profitability.net_margin"], value: 26, signal: 1, band: "positive", reason: null }, { id: "G1", label: "Growth", evidenceIds: ["growth.revenue_yoy"], value: null, signal: null, band: "not_comparable", reason: "Discontinued ops" }] },
        narrative: { status: "unavailable", reason: "all tiers failed", claims: [], rejected: [] }
    };
    const o = html(<RecommendationPanel result={result} onRetry={() => {}} />);
    it("shows verdict, both confidence parts, price-trend label and the not-a-forecast note", () => {
        expect(o).toContain("HOLD"); expect(o).toContain("data completeness"); expect(o).toContain("rule agreement"); expect(o).toContain("Price trend (descriptive)"); expect(o).toContain("not a forecast");
        expect(o).toContain("Rule-based score on historical data");
    });
    it("caveats: scorecard caveat, bank note and currency mismatch", () => { expect(o).toContain("Discontinued operations"); expect(o).toContain("Bank / insurer"); expect(o).toContain("Nothing is converted"); });
    it("narrative unavailable still shows the verdict plus a retry button", () => { expect(o).toContain("Narrative unavailable"); expect(o).toContain("Retry narrative"); });
    it("rules table lists each rule with signal text and an evidence chip; n/a rows say why", () => { expect(o).toContain("▲ +1"); expect(o).toContain("not comparable"); expect(o).toContain('data-evidence-chip="profitability.net_margin"'); });
});
