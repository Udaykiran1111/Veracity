import { Link } from "react-router-dom";
import { Star, FlaskConical, GitCompare } from "lucide-react";
import FreshnessBadge from "../common/FreshnessBadge";
import { Delta, FlashValue } from "../common/PriceDelta";
import CompanyLogo from "../common/CompanyLogo";
import { fmtNum, fmtPrice, isNum } from "../../lib/format";

// Live price from the SSE hook (falls back to the REST stats snapshot until the first tick).
export default function QuoteHeader({ stats, live, watched, onToggleWatch, onResearch, researchRunning }) {
    const m = stats.metrics;
    const lv = live && !live.unavailable ? live : null;
    const idx = stats.quoteType === "INDEX";            // index levels are points, not money
    const cur = idx ? null : stats.currency;
    const price = lv?.price ?? m.price.value;
    const change = lv?.change ?? m.change.value;
    const pct = lv?.changePercent ?? m.changePercent.value;
    const view = lv || { freshness: stats.freshness?.freshness, label: stats.freshness?.label, quoteTime: stats.quoteTime, timezone: stats.timezone, timezoneShort: stats.timezoneShort, stale: stats.freshness?.stale };
    return (
        <header className="panel flex flex-wrap items-start justify-between gap-4 p-4">
            <div className="flex min-w-0 items-start gap-3">
                <CompanyLogo symbol={stats.symbol} name={stats.name} className="h-11 w-11 shrink-0 rounded-lg text-lg" />
                <div className="min-w-0">
                    <h1 className="truncate text-xl font-semibold leading-tight sm:text-2xl">{stats.name || stats.symbol}</h1>
                    <p className="text-meta text-muted"><span className="num font-medium text-ink">{stats.symbol}</span> · {stats.exchange || "—"} · {idx ? "points" : stats.currency || "—"}{stats.quoteType === "ETF" ? " · ETF" : ""}</p>
                    <div className="mt-2 flex flex-wrap items-baseline gap-x-3 gap-y-1">
                        <p className="text-3xl font-semibold sm:text-4xl" aria-live="off">
                            <FlashValue value={price}><span className="num">{isNum(price) ? (idx ? fmtNum(price) : fmtPrice(price, cur)) : "—"}</span></FlashValue>
                            {!isNum(price) && <span className="sr-only">Price unavailable</span>}
                        </p>
                        <Delta change={change} percent={pct} className="text-base" />
                        <span className="text-meta text-muted">today</span>
                    </div>
                    <FreshnessBadge quote={view} className="mt-1" />
                </div>
            </div>
            <div className="flex flex-wrap items-center gap-2">
                <button type="button" className="btn" aria-pressed={watched} onClick={onToggleWatch} title="Add / remove (w). Saved in this browser only.">
                    <Star size={14} className={watched ? "fill-accent text-accent" : ""} aria-hidden="true" /> {watched ? "Watching" : "Watch"}
                </button>
                <Link to={`/compare?symbols=${encodeURIComponent(stats.symbol)}`} className="btn" data-testid="compare-button"><GitCompare size={14} aria-hidden="true" /> Compare</Link>
                <button type="button" className="btn btn-primary" onClick={onResearch} disabled={researchRunning} data-testid="research-button" title="Collect evidence, score it with published rules and write a checked summary">
                    <FlaskConical size={14} aria-hidden="true" /> {researchRunning ? "Researching…" : "Research this company"}
                </button>
            </div>
        </header>
    );
}
