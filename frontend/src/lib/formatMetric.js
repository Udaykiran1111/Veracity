import { DASH, fmtCompact, fmtNum, fmtPct, fmtPrice, fmtVolume, isNum } from "./format";

// Format a metric envelope item { value, unit, currency, source, asOf, derived, formula, inputs, note }.
export function formatMetric(m, fallbackCurrency) {
    if (!m || !isNum(m.value)) return DASH;
    const cur = m.currency || fallbackCurrency;
    switch (m.unit) {
        // amounts of a million or more are always compact (T/B/M, or Cr / L Cr for INR); smaller ones keep full precision
        case "currency": return Math.abs(m.value) >= 1e6 ? fmtCompact(m.value, cur) : fmtPrice(m.value, cur);
        case "percent": return fmtPct(m.value);
        case "ratio": return fmtNum(m.value, 2);
        case "shares": return fmtVolume(m.value, cur);
        default: return fmtNum(m.value, 2);
    }
}
