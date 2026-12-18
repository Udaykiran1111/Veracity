import { useQuery } from "@tanstack/react-query";
import { getJson } from "../../lib/api";
import { EmptyState, ErrorState, PartialNote, Skeleton } from "../common/States";
import { fmtInt } from "../../lib/format";

function hostOf(url) {
    try { return url ? new URL(url).hostname.replace(/^www\./, "") : null; } catch { return null; }
}
const Row = ({ k, v }) => (<div className="flex justify-between gap-4 border-b border-line/60 py-1.5 text-table"><dt className="text-muted">{k}</dt><dd className="m-0 text-right">{v ?? "—"}</dd></div>);

export default function AboutPanel({ symbol }) {
    const q = useQuery({ queryKey: ["about", symbol], queryFn: () => getJson(`/api/stocks/${encodeURIComponent(symbol)}/about`), staleTime: 3600_000 });
    if (q.isPending) return <div className="space-y-2"><Skeleton className="h-5 w-40" /><Skeleton className="h-24 w-full" /></div>;
    if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} title="About unavailable" />;
    const a = q.data.data;
    if (!a) return <EmptyState title="Company profile unavailable" reason={q.data.reason} />;
    const host = hostOf(a.website);
    return (
        <section aria-labelledby="about-h" className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_20rem]">
            <div>
                <h2 id="about-h" className="mb-2">About {a.name || symbol}</h2>
                <PartialNote missing={q.data.missing} className="mb-2" />
                {a.description ? <p className="whitespace-pre-line font-body text-table leading-relaxed text-ink/90">{a.description}</p> : <EmptyState title="No business description" reason="Yahoo Finance has no description for this symbol (common for ETFs and indices)." />}
                {a.officers?.length > 0 && (
                    <div className="mt-4">
                        <h3 className="mb-1 text-meta font-semibold text-muted">Key executives</h3>
                        <ul className="grid gap-x-6 sm:grid-cols-2">{a.officers.slice(0, 6).map((o) => <li key={o.name} className="border-b border-line/60 py-1 text-table">{o.name} <span className="text-muted">— {o.title}</span></li>)}</ul>
                    </div>
                )}
            </div>
            <dl>
                <Row k="Sector" v={a.sector} /><Row k="Industry" v={a.industry} /><Row k="CEO" v={a.ceo} />
                <Row k="Employees" v={a.employees ? fmtInt(a.employees) : null} /><Row k="Headquarters" v={[a.city, a.country].filter(Boolean).join(", ") || null} />
                <Row k="Website" v={a.website && host ? <a href={a.website} target="_blank" rel="noopener noreferrer" className="text-focus hover:underline">{host}</a> : null} />
                <Row k="Exchange" v={a.exchange} /><Row k="Currency" v={a.currency} />
            </dl>
        </section>
    );
}
