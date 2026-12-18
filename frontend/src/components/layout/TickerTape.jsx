import { Link } from "react-router-dom";
import useIndices from "../../hooks/useIndices";
import { fmtNum, fmtSignedPct, dirArrow, dirClass } from "../../lib/format";

// Scrolling tape of the market indices (REST data, refreshed every minute). Index levels are points, never currency.
export default function TickerTape() {
    const { list } = useIndices();
    const items = list.filter((i) => Number.isFinite(i.price));
    if (!items.length) return <div className="h-6 bg-surface" aria-hidden="true" />;
    const row = (suffix, dup = false) => items.map((i) => (
        <li key={i.symbol + suffix} className="flex shrink-0 items-baseline gap-2 px-3 py-1 text-meta">
            {dup ? <span className="font-semibold uppercase tracking-wider text-ink">{i.name || i.symbol}</span>
                : <Link to={`/stock/${encodeURIComponent(i.symbol)}`} className="font-semibold uppercase tracking-wider text-ink hover:text-accent">{i.name || i.symbol}</Link>}
            <span className="tick text-ink">{fmtNum(i.price)}</span>
            <span className={`tick ${dirClass(i.changePercent)}`}><span aria-hidden="true">{dirArrow(i.changePercent)}</span> {fmtSignedPct(i.changePercent)}</span>
        </li>
    ));
    return (
        <div className="tape overflow-hidden bg-surface" role="region" aria-label="Index ticker tape">
            <ul className="tape-track">{row("a")}<span className="contents" aria-hidden="true">{row("b", true)}</span></ul>
        </div>
    );
}
