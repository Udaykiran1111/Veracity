import { fmtTime } from "../../lib/format";

const STYLE = {
    live: "text-gain",
    delayed: "text-accent",
    closed: "text-muted",
    unknown: "text-muted"
};
const DOT = { live: "●", delayed: "◐", closed: "○", unknown: "?" };

// Live / Delayed / Closed badge + last quote time. Text + symbol, never colour alone.
export default function FreshnessBadge({ quote, className = "" }) {
    if (!quote || quote.unavailable) return <span className={`chip ${className}`}>Quote unavailable</span>;
    const f = quote.stale ? "delayed" : quote.freshness || "unknown";
    return (
        <span className={`inline-flex flex-wrap items-center gap-x-2 gap-y-0.5 text-meta ${className}`}>
            <span className={`chip ${STYLE[f] || STYLE.unknown}`} title="Data freshness as reported by Yahoo Finance">
                <span aria-hidden="true">{DOT[f] || DOT.unknown}</span> {quote.stale ? "Data may be outdated" : quote.label}
            </span>
            {quote.quoteTime && <span className="text-muted">Last quote <time dateTime={quote.quoteTime} className="num">{fmtTime(quote.quoteTime, quote.timezone, quote.timezoneShort)}</time></span>}
        </span>
    );
}
