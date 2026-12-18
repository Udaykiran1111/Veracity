import { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { getJson } from "../../lib/api";
import { Delta } from "../common/PriceDelta";
import { EmptyState, ErrorState, Skeleton } from "../common/States";
import { fmtPrice, fmtVolume } from "../../lib/format";

const KINDS = [["gainers", "Gainers"], ["losers", "Losers"], ["active", "Most active"]];

export default function MoversTable({ region, onRegionChange: setRegion }) {
    const [kind, setKind] = useState("gainers");
    const q = useQuery({ queryKey: ["movers", region, kind], queryFn: () => getJson("/api/market/movers/list", { kind, region }), refetchInterval: 60_000, staleTime: 30_000 });
    const rows = q.data?.quotes || [];
    return (
        <section className="panel p-3 sm:p-4" aria-labelledby="movers-h">
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                <h2 id="movers-h" className="text-base font-semibold">Market movers</h2>
                <div className="flex flex-wrap items-center gap-2">
                    <div role="group" aria-label="Region" className="flex overflow-hidden rounded-md">
                        {[["us", "US"], ["india", "India"]].map(([k, l]) => <button key={k} type="button" aria-pressed={region === k} onClick={() => setRegion(k)} className={`px-3 py-1 text-meta ${region === k ? "font-semibold text-accent underline decoration-2 underline-offset-[5px]" : "text-muted hover:text-ink"}`}>{l}</button>)}
                    </div>
                    <div role="tablist" aria-label="Movers type" className="flex">
                        {KINDS.map(([k, l]) => <button key={k} type="button" role="tab" aria-selected={kind === k} onClick={() => setKind(k)} className="tab">{l}</button>)}
                    </div>
                </div>
            </div>
            {q.isPending ? <div className="space-y-2">{Array.from({ length: 6 }, (_, i) => <Skeleton key={i} className="h-7 w-full" />)}</div>
                : q.isError ? <ErrorState error={q.error} onRetry={() => q.refetch()} title="Movers unavailable" />
                    : q.data.unavailable ? <EmptyState title="Movers unavailable" reason={q.data.reason} />
                        : rows.length === 0 ? <EmptyState title="No movers right now" reason={region === "india" ? "No constituent moved in this direction in the latest session." : "The provider returned no rows."} />
                            : (
                                <div className="overflow-x-auto">
                                    <table className="w-full text-table">
                                        <caption className="sr-only">{KINDS.find((k) => k[0] === kind)[1]} — {region.toUpperCase()}</caption>
                                        <thead className="text-left text-meta text-muted"><tr><th scope="col" className="py-1.5 pr-2">Symbol</th><th scope="col" className="hidden py-1.5 pr-2 sm:table-cell">Name</th><th scope="col" className="num py-1.5 pr-2 text-right">Price</th><th scope="col" className="num py-1.5 pr-2 text-right">Change</th><th scope="col" className="num hidden py-1.5 text-right sm:table-cell">Volume</th></tr></thead>
                                        <tbody>
                                            {rows.map((r) => (
                                                <tr key={r.symbol} className="border-t border-line/60 hover:bg-surface2/60">
                                                    <td className="py-1.5 pr-2"><Link to={`/stock/${encodeURIComponent(r.symbol)}`} className="num font-medium hover:underline">{r.symbol}</Link></td>
                                                    <td className="hidden max-w-[16rem] truncate py-1.5 pr-2 text-muted sm:table-cell">{r.name}</td>
                                                    <td className="num py-1.5 pr-2 text-right">{fmtPrice(r.price, r.currency)}</td>
                                                    <td className="py-1.5 pr-2 text-right"><Delta percent={r.changePercent} /></td>
                                                    <td className="num hidden py-1.5 text-right text-muted sm:table-cell">{fmtVolume(r.volume, r.currency)}</td>
                                                </tr>
                                            ))}
                                        </tbody>
                                    </table>
                                </div>
                            )}
            {q.data?.basis && <p className="mt-2 text-caption text-muted">{q.data.basis}{q.data.sessionClosed ? " Market closed: figures are from the last session." : ""}</p>}
            {q.data && !q.data.unavailable && region === "us" && <p className="mt-2 text-caption text-muted">Source: Yahoo Finance screener (US).</p>}
        </section>
    );
}
