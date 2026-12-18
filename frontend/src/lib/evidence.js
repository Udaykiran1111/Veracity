import { DASH, fmtCompact, fmtInt, fmtNum, fmtPct, fmtPrice, fmtVolume, isNum } from "./format";

// Format a backend Evidence item (or a stats metric normalised to the same shape) for display.
export function formatEvidence(e) {
    if (!e) return DASH;
    if (e.status && e.status !== "ok") return ({ unavailable: "Data unavailable", not_meaningful: "Not meaningful", not_applicable: "Not applicable", not_comparable: "Not comparable" })[e.status] || DASH;
    const v = e.value;
    if (v === null || v === undefined || v === "") return "Data unavailable";
    switch (e.unit) {
        case "currency": return Math.abs(v) >= 1e6 ? fmtCompact(v, e.currency) : fmtPrice(v, e.currency);
        case "percent": return fmtPct(v);
        case "ratio": return `${fmtNum(v, 2)}x`;
        case "shares": return fmtVolume(v, e.currency);
        case "count": return fmtInt(v);
        case "text": return String(v);
        default: return isNum(v) ? fmtNum(v, Math.abs(v) < 10 ? 3 : 2) : String(v);
    }
}

// A key-statistics metric ({value, unit, currency, source, asOf, derived, formula, inputs, note}) -> evidence-drawer item.
export function fromMetric(label, metric, ctx = {}) {
    const m = metric || {};
    return {
        id: ctx.symbol ? `${ctx.symbol}:${label}` : label, label, value: m.value ?? null, unit: m.unit === "number" ? "number" : m.unit, currency: m.currency || ctx.currency || null,
        status: m.value === null || m.value === undefined ? "unavailable" : "ok", reason: "Not provided by Yahoo Finance",
        source: m.source || "yahoo", sourceUrl: ctx.symbol ? `https://finance.yahoo.com/quote/${encodeURIComponent(ctx.symbol)}/key-statistics` : null,
        asOf: m.asOf || null, fetchedAt: ctx.fetchedAt || null, provider: ctx.provider || "yahoo",
        derived: !!m.derived, formula: m.formula, inputs: m.inputs, note: m.note || null, approximate: m.approximate
    };
}
