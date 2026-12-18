import { Link } from "react-router-dom";
import { X } from "lucide-react";
import useWatchlist from "../../hooks/useWatchlist";
import useLiveQuotes from "../../hooks/useLiveQuotes";
import { Delta, FlashValue } from "../common/PriceDelta";
import { fmtPrice } from "../../lib/format";

export default function WatchlistPanel() {
    const { items, remove } = useWatchlist();
    const live = useLiveQuotes(items.map((i) => i.symbol));
    return (
        <section className="panel p-3 sm:p-4" aria-labelledby="wl-h">
            <h2 id="wl-h" className="mb-2">Watchlist</h2>
            {items.length === 0 ? <p className="text-meta text-muted">Empty. Open a stock and press <kbd className="num rounded px-1">w</kbd> or use “Watch”. Saved in this browser only.</p> : (
                <ul className="divide-y divide-line/60">
                    {items.map((w) => {
                        const q = live.quotes[w.symbol];
                        const ok = q && !q.unavailable;
                        return (
                            <li key={w.symbol} className="flex items-center gap-2 py-1.5">
                                <Link to={`/stock/${encodeURIComponent(w.symbol)}`} className="min-w-0 flex-1 hover:underline"><span className="num font-medium">{w.symbol}</span> <span className="truncate text-meta text-muted">{w.name}</span></Link>
                                <div className="text-right text-meta"><p className="num"><FlashValue value={ok ? q.price : null}>{ok ? fmtPrice(q.price, q.currency) : "—"}</FlashValue></p>{ok && <Delta percent={q.changePercent} />}</div>
                                <button type="button" className="rounded p-1 text-muted hover:text-ink" onClick={() => remove(w.symbol)} aria-label={`Remove ${w.symbol} from watchlist`}><X size={14} aria-hidden="true" /></button>
                            </li>
                        );
                    })}
                </ul>
            )}
        </section>
    );
}
