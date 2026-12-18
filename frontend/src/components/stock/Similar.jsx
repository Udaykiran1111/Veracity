import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { getJson } from "../../lib/api";
import { Delta } from "../common/PriceDelta";
import { EmptyState, ErrorState, PartialNote, Skeleton } from "../common/States";
import { fmtCompact, fmtPrice } from "../../lib/format";

const LEVEL = { industry: "same industry", "industry+sector": "same industry, topped up with same sector", sector: "same sector (no other company in the peer universe shares this exact industry)" };

export default function Similar({ symbol }) {
    const q = useQuery({ queryKey: ["peers", symbol], queryFn: () => getJson(`/api/stocks/${encodeURIComponent(symbol)}/peers`), staleTime: 5 * 60_000 });
    if (q.isPending) return <div className="space-y-2">{Array.from({ length: 5 }, (_, i) => <Skeleton key={i} className="h-8 w-full" />)}</div>;
    if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} title="Similar companies unavailable" />;
    if (q.data.status === "unavailable") return <EmptyState title="Similar companies unavailable" reason={q.data.reason} />;
    const d = q.data.data;
    return (
        <section aria-labelledby="sim-h">
            <h2 id="sim-h" className="mb-1">Similar companies</h2>
            <p className="mb-2 text-meta text-muted">Matched by {LEVEL[d.matchLevel] || d.matchLevel}, same region, nearest market cap. Industry: {d.target?.industry || "—"}.</p>
            <PartialNote missing={q.data.missing} className="mb-2" />
            <div className="overflow-x-auto rounded-lg">
                <table className="w-full min-w-[32rem] text-table">
                    <caption className="sr-only">Similar companies to {symbol}</caption>
                    <thead className="bg-surface2 text-left text-meta text-muted"><tr><th scope="col" className="px-2 py-2">Company</th><th scope="col" className="num px-2 py-2 text-right">Price</th><th scope="col" className="px-2 py-2 text-right">Change</th><th scope="col" className="num px-2 py-2 text-right">Market cap</th><th scope="col" className="hidden px-2 py-2 sm:table-cell">Industry</th></tr></thead>
                    <tbody>
                        {d.peers.map((p) => (
                            <tr key={p.symbol} className="border-t border-line/60 hover:bg-surface2/50">
                                <td className="px-2 py-1.5"><Link to={`/stock/${encodeURIComponent(p.symbol)}`} className="hover:underline"><span className="num font-medium">{p.symbol}</span> <span className="text-muted">{p.name}</span></Link></td>
                                <td className="num px-2 py-1.5 text-right">{fmtPrice(p.price, p.currency)}</td>
                                <td className="px-2 py-1.5 text-right"><Delta percent={p.changePercent} /></td>
                                <td className="num px-2 py-1.5 text-right">{fmtCompact(p.marketCap, p.currency)}</td>
                                <td className="hidden px-2 py-1.5 text-muted sm:table-cell">{p.industry || "—"}</td>
                            </tr>
                        ))}
                    </tbody>
                </table>
            </div>
            <p className="mt-2 text-caption text-muted">Peer universe: S&amp;P 500 (US) and Nifty 50 + Next 50 (India), config lists last reviewed {d.universeReviewed || "—"}; sector/industry from Yahoo Finance.</p>
        </section>
    );
}
