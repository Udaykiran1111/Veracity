import { useQuery } from "@tanstack/react-query";
import { getJson } from "../../lib/api";
import { EmptyState, ErrorState, PartialNote, Skeleton } from "../common/States";
import { fmtDateTime, timeAgo } from "../../lib/format";

const SOURCE = { yahoo: "Yahoo Finance", "google-news": "Google News", tavily: "Web search" };

export default function StockNews({ symbol, timezone, timezoneShort }) {
    const q = useQuery({ queryKey: ["news", symbol], queryFn: () => getJson(`/api/stocks/${encodeURIComponent(symbol)}/news`), staleTime: 5 * 60_000 });
    if (q.isPending) return <div className="space-y-3">{Array.from({ length: 5 }, (_, i) => <Skeleton key={i} className="h-14 w-full" />)}</div>;
    if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} title="News unavailable" />;
    if (q.data.status === "unavailable") return <EmptyState title="News unavailable" reason={q.data.reason} />;
    const items = q.data.data.items;
    return (
        <section aria-labelledby="news-h">
            <h2 id="news-h" className="mb-2">News</h2>
            <PartialNote missing={q.data.missing} className="mb-2" />
            <ul className="divide-y divide-line/60">
                {items.map((n) => (
                    <li key={n.url} className="py-2.5">
                        <a href={n.url} target="_blank" rel="noopener noreferrer" className="font-body text-table font-medium hover:underline">{n.title}</a>
                        {n.snippet && <p className="mt-0.5 line-clamp-2 font-body text-meta text-muted">{n.snippet}</p>}
                        <p className="mt-0.5 flex flex-wrap items-center gap-x-2 text-caption text-muted">
                            <span>{n.publisher || "—"}</span>{n.publishedAt && <time dateTime={n.publishedAt} title={fmtDateTime(n.publishedAt, timezone, timezoneShort)}>{timeAgo(n.publishedAt)}{timezone ? ` · ${fmtDateTime(n.publishedAt, timezone, timezoneShort)}` : ""}</time>}
                            <span className="chip px-1.5 py-0 text-[10px]">{SOURCE[n.source] || n.source}</span>
                        </p>
                    </li>
                ))}
            </ul>
            <p className="mt-2 text-caption text-muted">Headlines are third-party content; VERACITY does not endorse or verify them.</p>
        </section>
    );
}
