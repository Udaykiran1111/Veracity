import useLiveQuotes from "../../hooks/useLiveQuotes";
import MiniChart from "../chart/MiniChart";
import { Delta, FlashValue } from "../common/PriceDelta";
import { ErrorState, Skeleton } from "../common/States";
import { fmtNum } from "../../lib/format";

export default function IndicesStrip({ indices, selected, onSelect }) {
    const { qs, list, pending, allFailed } = indices;
    const live = useLiveQuotes(list.map((i) => i.symbol));
    if (pending) return <div className="flex gap-3 overflow-hidden" aria-busy="true">{Array.from({ length: 5 }, (_, i) => <Skeleton key={i} className="h-[104px] w-44 shrink-0" />)}</div>;
    if (allFailed) return <ErrorState error={qs[0].error} onRetry={() => qs.forEach((q) => q.refetch())} title="Indices unavailable" />;
    return (
        <ul className="relative flex gap-3 overflow-x-auto pb-2" aria-label="Market indices">
            {list.map((base) => {
                const v = { ...base, ...(live.quotes[base.symbol] && !live.quotes[base.symbol].unavailable ? live.quotes[base.symbol] : {}) };
                const on = selected === v.symbol;
                return (
                    <li key={v.symbol} className="shrink-0">
                        <button type="button" aria-pressed={on} onClick={() => onSelect(v.symbol)}
                            className={`panel block h-full w-44 p-3 text-left transition-colors ${on ? "bg-surface2 shadow-[inset_0_-2px_0_rgb(var(--accent))]" : "hover:bg-surface2"}`}>
                            <p className="truncate text-meta text-muted">{v.name || v.symbol}</p>
                            <p className="mt-0.5 text-lg font-semibold"><FlashValue value={v.price}><span className="num">{fmtNum(v.price)}</span></FlashValue></p>
                            <Delta change={v.change} percent={v.changePercent} className="text-meta" />
                            <div className="mt-1.5"><MiniChart symbol={v.symbol} /></div>
                            <p className="mt-1 text-caption text-muted">{v.label}</p>
                        </button>
                    </li>
                );
            })}
        </ul>
    );
}
