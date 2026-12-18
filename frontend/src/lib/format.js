// Null-safe formatters. Missing data renders as an em dash ("Data unavailable"); never 0, never an estimate.
export const DASH = "—";
export const isNum = (v) => typeof v === "number" && Number.isFinite(v);

const SYMBOLS = { USD: "$", INR: "₹", EUR: "€", GBP: "£", JPY: "¥", CAD: "C$", AUD: "A$", HKD: "HK$", CNY: "¥", CHF: "CHF " };
export const currencySymbol = (code) => (code ? SYMBOLS[String(code).toUpperCase()] || `${String(code).toUpperCase()} ` : "");

// INR amounts use Indian digit grouping (1,28,470.00); everything else uses US grouping.
const isInr = (c) => String(c || "").toUpperCase() === "INR";
const localeFor = (currency) => (isInr(currency) ? "en-IN" : "en-US");

export const fmtNum = (v, d = 2, currency) => (isNum(v) ? v.toLocaleString(localeFor(currency), { minimumFractionDigits: d, maximumFractionDigits: d }) : DASH);
export const fmtInt = (v, currency) => (isNum(v) ? Math.round(v).toLocaleString(localeFor(currency)) : DASH);
// Sign goes BEFORE the currency symbol: -$1.20, -₹6.68 (never $-1.20). Uses the true minus sign U+2212.
export const fmtPrice = (v, currency, d = 2) => (isNum(v) ? `${v < 0 ? "−" : ""}${currencySymbol(currency)}${fmtNum(Math.abs(v), d, currency)}` : DASH);
export const fmtPct = (v, d = 2) => (isNum(v) ? `${v < 0 ? "−" : ""}${fmtNum(Math.abs(v), d)}%` : DASH);
export const fmtSigned = (v, d = 2) => (isNum(v) ? `${v > 0 ? "+" : v < 0 ? "−" : ""}${fmtNum(Math.abs(v), d)}` : DASH);
export const fmtSignedPct = (v, d = 2) => (isNum(v) ? `${v > 0 ? "+" : v < 0 ? "−" : ""}${fmtNum(Math.abs(v), d)}%` : DASH);

// Big money amounts, one unit scheme per currency.
//   INR: Indian grouping and units  ₹3.72 L Cr (>= 1 lakh crore) | ₹98,208 Cr (>= 1,000 Cr) | ₹456.30 Cr | ₹12.50 L | ₹9,500
//   other: T / B / M / K with 2 decimals.
export function fmtCompact(v, currency) {
    if (!isNum(v)) return DASH;
    const sym = currencySymbol(currency);
    const a = Math.abs(v), sign = v < 0 ? "−" : "";
    if (isInr(currency)) {
        if (a >= 1e12) return `${sign}${sym}${(a / 1e12).toFixed(2)} L Cr`;
        if (a >= 1e10) return `${sign}${sym}${Math.round(a / 1e7).toLocaleString("en-IN")} Cr`;
        if (a >= 1e7) return `${sign}${sym}${(a / 1e7).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })} Cr`;
        if (a >= 1e5) return `${sign}${sym}${(a / 1e5).toFixed(2)} L`;
        return `${sign}${sym}${fmtNum(a, a >= 1000 ? 0 : 2, "INR")}`;
    }
    if (a >= 1e12) return `${sign}${sym}${(a / 1e12).toFixed(2)}T`;
    if (a >= 1e9) return `${sign}${sym}${(a / 1e9).toFixed(2)}B`;
    if (a >= 1e6) return `${sign}${sym}${(a / 1e6).toFixed(2)}M`;
    if (a >= 1e3) return `${sign}${sym}${(a / 1e3).toFixed(2)}K`;
    return `${sign}${sym}${fmtNum(a, 2)}`;
}

// Share counts. Indian listings use L (lakh) / Cr (crore); others K / M / B.
export function fmtVolume(v, currency) {
    if (!isNum(v)) return DASH;
    if (isInr(currency)) {
        if (v >= 1e7) return `${(v / 1e7).toFixed(2)} Cr`;
        if (v >= 1e5) return `${(v / 1e5).toFixed(2)} L`;
        return Math.round(v).toLocaleString("en-IN");
    }
    if (v >= 1e9) return `${(v / 1e9).toFixed(2)}B`;
    if (v >= 1e6) return `${(v / 1e6).toFixed(2)}M`;
    if (v >= 1e3) return `${(v / 1e3).toFixed(1)}K`;
    return String(Math.round(v));
}

// ---- Exchange time. Everything the user reads is shown in the EXCHANGE's own time zone, with an abbreviation.
// US zones read "ET" (the abbreviation changes between EST/EDT, the exchange clock is always "Eastern Time").
const ABBR = { EST: "ET", EDT: "ET", CST: "CT", CDT: "CT", MST: "MT", MDT: "MT", PST: "PT", PDT: "PT" };
export function tzAbbr(timeZone, date = new Date(), provided) {
    if (provided) return ABBR[provided] || provided;
    if (timeZone === "Asia/Kolkata" || timeZone === "Asia/Calcutta") return "IST";
    try {
        const p = new Intl.DateTimeFormat("en-US", { timeZone, timeZoneName: "short" }).formatToParts(date).find((x) => x.type === "timeZoneName")?.value;
        return ABBR[p] || p || "";
    } catch { return ""; }
}
const toDate = (iso) => { if (!iso) return null; const d = new Date(iso); return Number.isNaN(d.getTime()) ? null : d; };

// "1:49 PM ET". With a time zone name it is the exchange's clock; without one we say "local" instead of guessing.
export function fmtTime(iso, timeZone, short) {
    const d = toDate(iso);
    if (!d) return DASH;
    const t = d.toLocaleTimeString("en-US", { timeZone: timeZone || undefined, hour: "numeric", minute: "2-digit" });
    return `${t} ${timeZone ? tzAbbr(timeZone, d, short) : "(your time)"}`.trim();
}
// "Dec 11, 1:49 PM ET"
export function fmtDateTime(iso, timeZone, short) {
    const d = toDate(iso);
    if (!d) return DASH;
    const t = d.toLocaleString("en-US", { timeZone: timeZone || undefined, month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
    return `${t} ${timeZone ? tzAbbr(timeZone, d, short) : "(your time)"}`.trim();
}
export function timeAgo(iso, now = Date.now()) {
    const t = iso ? Date.parse(iso) : NaN;
    if (!Number.isFinite(t)) return "";
    const s = Math.max(0, Math.round((now - t) / 1000));
    if (s < 60) return `${s}s ago`;
    if (s < 3600) return `${Math.floor(s / 60)}m ago`;
    if (s < 86400) return `${Math.floor(s / 3600)}h ago`;
    return `${Math.floor(s / 86400)}d ago`;
}

// Direction helpers: colour is ALWAYS paired with an arrow and a sign (colour-blind safe).
export const direction = (v) => (!isNum(v) || v === 0 ? "flat" : v > 0 ? "up" : "down");
export const dirClass = (v) => ({ up: "text-gain", down: "text-loss", flat: "text-muted" })[direction(v)];
export const dirArrow = (v) => ({ up: "▲", down: "▼", flat: "–" })[direction(v)];
