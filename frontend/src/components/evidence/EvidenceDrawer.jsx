import { useEffect, useRef } from "react";
import { X, ExternalLink } from "lucide-react";
import { formatEvidence } from "../../lib/evidence";
import { fmtDateTime } from "../../lib/format";

const STATUS = { ok: "OK", unavailable: "Data unavailable", not_meaningful: "Not meaningful", not_applicable: "Not applicable", not_comparable: "Not comparable" };
const when = (iso) => (iso ? fmtDateTime(iso, "UTC").replace(/ UTC$/, "") + " UTC" : "—");

function Row({ k, children }) {
    return (<><dt className="mt-3 text-muted">{k}</dt><dd className="m-0 break-words text-table">{children}</dd></>);
}

// Right-side drawer: value, unit/currency, source + link, asOf, fetchedAt, provider, and for derived values the formula and inputs.
export default function EvidenceDrawer({ item, onClose }) {
    const closeRef = useRef(null);
    const panelRef = useRef(null);
    useEffect(() => {
        if (!item) return undefined;
        closeRef.current?.focus();
        const onKey = (e) => {
            if (e.key === "Escape") { e.stopPropagation(); onClose(); return; }
            if (e.key !== "Tab") return;
            const f = panelRef.current?.querySelectorAll("a[href], button:not([disabled])");
            if (!f || !f.length) return;
            const first = f[0], last = f[f.length - 1];
            if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
            else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
        };
        document.addEventListener("keydown", onKey, true);
        return () => document.removeEventListener("keydown", onKey, true);
    }, [item, onClose]);
    if (!item) return null;
    const inputs = item.inputs && Object.keys(item.inputs).length ? Object.entries(item.inputs) : [];
    return (
        <div className="fixed inset-0 z-50" data-testid="evidence-drawer">
            <button type="button" aria-label="Close evidence details" tabIndex={-1} className="absolute inset-0 bg-black/50" onClick={onClose} />
            <aside ref={panelRef} role="dialog" aria-modal="true" aria-labelledby="ev-title" className="absolute inset-y-0 right-0 flex w-[min(100vw,26rem)] flex-col bg-surface shadow-2xl">
                <div className="flex items-start justify-between gap-3 px-4 py-3">
                    <div className="min-w-0">
                        <p className="text-caption uppercase tracking-wider text-muted">Evidence</p>
                        <h2 id="ev-title" className="break-words">{item.label}</h2>
                    </div>
                    <button ref={closeRef} type="button" className="btn px-2" onClick={onClose} aria-label="Close"><X size={14} aria-hidden="true" /></button>
                </div>
                <div className="flex-1 overflow-y-auto px-4 pb-6">
                    <p className="mt-4 break-words text-2xl font-semibold" style={{ fontFamily: "var(--font-mono, 'IBM Plex Mono'), monospace" }}>{formatEvidence(item)}</p>
                    <dl>
                        <Row k="Status">{STATUS[item.status] || item.status}{item.reason && item.status !== "ok" ? <span className="block font-body text-meta text-muted">{item.reason}</span> : null}</Row>
                        <Row k="Unit / currency">{item.unit || "—"}{item.currency ? ` · ${item.currency}` : ""}</Row>
                        <Row k="Source">{item.source || "—"}{item.sourceUrl && /^https:\/\//.test(item.sourceUrl) ? <a href={item.sourceUrl} target="_blank" rel="noopener noreferrer" className="mt-0.5 flex items-center gap-1 break-all text-focus underline">{item.sourceUrl}<ExternalLink size={12} aria-hidden="true" /></a> : null}</Row>
                        <Row k="Provider">{item.provider || "yahoo"}</Row>
                        <Row k="As of"><time dateTime={item.asOf || undefined}>{item.asOf ? (String(item.asOf).length <= 10 ? item.asOf : when(item.asOf)) : "—"}</time></Row>
                        <Row k="Fetched at"><time dateTime={item.fetchedAt || undefined}>{when(item.fetchedAt)}</time></Row>
                        {item.derived && (
                            <>
                                <Row k="Derived by VERACITY"><span className="font-body">{item.formula}</span>{item.approximate ? <span className="block text-meta text-muted">Approximation.</span> : null}</Row>
                                {inputs.length > 0 && <Row k="Inputs"><ul className="m-0 list-none space-y-0.5 p-0">{inputs.map(([k, v]) => <li key={k}><span className="text-muted">{k}:</span> <span className="tick">{v === null ? "unavailable" : String(v)}</span></li>)}</ul></Row>}
                            </>
                        )}
                        {item.note && <Row k="Note"><span className="font-body">{item.note}</span></Row>}
                        {item.id && <Row k="Evidence ID"><code className="break-all text-meta">{item.id}</code></Row>}
                    </dl>
                    <p className="mt-6 font-body text-caption text-muted">Third-party data. Not financial advice. “Data unavailable” means the provider returned no value; it is never replaced by an estimate.</p>
                </div>
            </aside>
        </div>
    );
}
