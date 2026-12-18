const STYLE = {
    BUY: ["bg-surface text-gain", "▲"],
    HOLD: ["bg-surface text-accent", "◆"],
    AVOID: ["bg-surface text-loss", "▼"],
    "INSUFFICIENT DATA": ["bg-surface text-muted", "?"]
};
// Verdict badge: text + symbol, never colour alone.
export default function VerdictBadge({ verdict, size = "lg" }) {
    const [cls, sym] = STYLE[verdict] || STYLE["INSUFFICIENT DATA"];
    return (
        <span role="status" aria-label={`Verdict: ${verdict || "unavailable"}`} data-testid="verdict-badge"
            className={`inline-flex items-center gap-2 px-3 py-1 shadow-[inset_0_-2px_0_currentColor] font-bold uppercase tracking-widest ${cls} ${size === "lg" ? "text-xl" : "text-meta"}`}>
            <span aria-hidden="true">{sym}</span>{verdict || "—"}
        </span>
    );
}
