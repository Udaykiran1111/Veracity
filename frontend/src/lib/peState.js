import { fmtPrice, isNum } from "./format";

// P/E is "not meaningful" (N/M) when trailing EPS is zero or negative. The data exists; the ratio just has no meaning.
export function peState(pe, eps, currency) {
    if (isNum(pe?.value)) return null;
    if (isNum(eps?.value) && eps.value <= 0) {
        const kind = eps.value < 0 ? "negative" : "zero";
        const shown = fmtPrice(eps.value, currency);
        return {
            display: `N/M (${kind} earnings)`,
            metric: { ...pe, note: `Not meaningful: trailing EPS is ${shown}. P/E = price ÷ EPS has no useful value when earnings are ${kind}. Yahoo returns no P/E in this case.`, source: "derived from yahoo.quote EPS" }
        };
    }
    return null;
}
