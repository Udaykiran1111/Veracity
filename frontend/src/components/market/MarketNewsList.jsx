import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { getJson } from "../../lib/api";
import { EmptyState, ErrorState, PartialNote, Skeleton } from "../common/States";
import { fmtDateTime, timeAgo } from "../../lib/format";

const SOURCE = { yahoo: "Yahoo Finance", "google-news": "Google News", tavily: "Web search" };
const TZ = { us: "America/New_York", india: "Asia/Kolkata" };

// Market news follows the US / India switch. India = Google News (headline + link only) + Tavily web search, each item attributed.
export default function MarketNewsList({ region = "us", limit = 6 }) {
    const [all, setAll] = useState(false);
    const q = useQuery({ queryKey: ["market-news", region], queryFn: () => getJson("/api/market/news/feed", { region }), staleTime: 5 * 60_000, refetchInterval: 10 * 60_000 });
    const items = q.data?.news || [];
    const unavailable = q.data?.status === "unavailable";
    const label = region === "india" ? "India" : "US";
    return (
        <section className="panel p-3 sm:p-4" aria-labelledby="mn-h">
            <h2 id="mn-h" className="mb-2">Market news <span className="text-meta font-normal text-muted">· {label}</span></h2>
            {q.isPending ? <div className="space-y-2" aria-busy="true">{Array.from({ length: 5 }, (_, i) => <Skeleton key={i} className="h-10 w-full" />)}</div>
                : q.isError ? <ErrorState error={q.error} onRetry={() => q.refetch()} title="News unavailable" />
                    : unavailable || items.length === 0 ? <EmptyState title="No market news" reason={q.data?.reason || "The provider returned no articles."} />
                        : (
                            <>
                                <PartialNote missing={q.data?.missing} className="mb-2" />
                                <ul className="divide-y divide-line/60">
                                    {items.slice(0, all ? 12 : limit).map((n) => (
                                        <li key={n.id || n.url} className="py-2">
                                            <a href={n.url} target="_blank" rel="noopener noreferrer" className="font-body text-table font-medium hover:underline">{n.title}</a>
                                            <p className="mt-0.5 flex flex-wrap items-center gap-x-2 text-caption text-muted">
                                                <span>{n.publisher || "—"}</span>
                                                {n.publishedAt && <time dateTime={n.publishedAt} title={fmtDateTime(n.publishedAt, TZ[region])}>{timeAgo(n.publishedAt)} · {fmtDateTime(n.publishedAt, TZ[region])}</time>}
                                                {n.relatedTickers?.length ? <span>{n.relatedTickers.slice(0, 3).join(", ")}</span> : null}
                                                <span className="chip px-1.5 py-0 text-[10px]">{SOURCE[n.source] || n.source}</span>
                                            </p>
                                        </li>
                                    ))}
                                </ul>
                                {items.length > limit && (
                                    <button type="button" className="mt-1 text-meta text-accent hover:underline" aria-expanded={all} onClick={() => setAll((v) => !v)}>
                                        {all ? "Show fewer" : `Show ${Math.min(items.length, 12) - limit} more`}
                                    </button>
                                )}
                            </>
                        )}
            <p className="mt-2 text-caption text-muted">{region === "india" ? "Sources: Google News (headlines and links only) and web search. Third-party content; not verified by VERACITY." : "Source: Yahoo Finance news. Third-party content; not verified by VERACITY."}</p>
        </section>
    );
}
