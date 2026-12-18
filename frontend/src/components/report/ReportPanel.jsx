import { useRef } from "react";
import { useQuery } from "@tanstack/react-query";
import { Download, Printer } from "lucide-react";
import { API_BASE } from "../../lib/api";
import { ErrorState, Skeleton } from "../common/States";

async function fetchReport(symbol) {
    const res = await fetch(`${API_BASE}/api/report/${encodeURIComponent(symbol)}?format=html`);
    if (!res.ok) { const e = new Error(res.status === 404 ? "Symbol not found" : "The report could not be generated right now."); e.status = res.status; throw e; }
    return res.text();
}

// Report tab: preview of the server-rendered print-ready HTML (sandboxed iframe) + Markdown / HTML download + print.
export default function ReportPanel({ symbol }) {
    const frame = useRef(null);
    const q = useQuery({ queryKey: ["report", symbol], queryFn: () => fetchReport(symbol), staleTime: 5 * 60_000, retry: false });
    const url = (format) => `${API_BASE}/api/report/${encodeURIComponent(symbol)}?format=${format}&download=1`;
    return (
        <section aria-labelledby="rep-h" data-testid="report-panel">
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                <h2 id="rep-h">Report</h2>
                <div className="flex flex-wrap gap-2">
                    <a className="btn" href={url("md")} download data-testid="download-md"><Download size={13} aria-hidden="true" /> Markdown</a>
                    <a className="btn" href={url("html")} download data-testid="download-html"><Download size={13} aria-hidden="true" /> HTML</a>
                    <button type="button" className="btn" disabled={!q.data} onClick={() => frame.current?.contentWindow?.print()}><Printer size={13} aria-hidden="true" /> Print / save as PDF</button>
                </div>
            </div>
            {q.isPending ? (
                <div role="status" aria-busy="true"><p className="mb-2 font-body text-meta text-muted">Generating the report. If research has not been run for this company yet this runs it first, which can take up to a minute.</p><Skeleton className="h-96 w-full" /></div>
            ) : q.isError ? <ErrorState error={q.error} onRetry={() => q.refetch()} title="Report unavailable" />
                : <iframe ref={frame} title={`Research report for ${symbol}`} sandbox="allow-same-origin allow-modals" srcDoc={q.data} className="h-[75vh] w-full bg-white" data-testid="report-frame" />}
            <p className="mt-2 font-body text-caption text-muted">The report contains the summary, verdict and rules, metric tables, news links, caveats, peers and a full evidence appendix. Not financial advice.</p>
        </section>
    );
}
