// Normalised percent-change series for the Compare page. Pure functions (unit tested).
// Each series is rebased to 0% at its own first close in the selected range; series are merged on the union of timestamps
// and forward-filled (a market that is closed keeps its last value). A value before a series' first point stays null.
export function toPercent(points) {
    const clean = (points || []).filter((p) => Number.isFinite(p.c) && p.t);
    if (!clean.length || !clean[0].c) return [];
    const base = clean[0].c;
    return clean.map((p) => ({ t: Date.parse(p.t), pct: (p.c / base - 1) * 100 }));
}

export function mergeSeries(seriesBySymbol) {
    const syms = Object.keys(seriesBySymbol);
    const ts = [...new Set(syms.flatMap((s) => seriesBySymbol[s].map((p) => p.t)))].sort((a, b) => a - b);
    const idx = Object.fromEntries(syms.map((s) => [s, 0]));
    const last = Object.fromEntries(syms.map((s) => [s, null]));
    return ts.map((t) => {
        const row = { t };
        for (const s of syms) {
            const arr = seriesBySymbol[s];
            while (idx[s] < arr.length && arr[idx[s]].t <= t) { last[s] = arr[idx[s]].pct; idx[s]++; }
            row[s] = last[s];
        }
        return row;
    });
}

export const parseSymbols = (raw) => [...new Set(String(raw || "").split(",").map((s) => s.trim().toUpperCase()).filter((s) => /^[A-Z0-9^][A-Z0-9.\-=^&]{0,14}$/.test(s)))].slice(0, 3);
