import { useEffect, useMemo, useRef, useState } from "react";
import { Loader2, RefreshCw, Send, Trash2 } from "lucide-react";
import { EvidenceChip } from "../research/RecommendationPanel";

const SUGGESTED = ["What is the net profit margin?", "How much debt does the company have?", "What is the P/E ratio?", "Is free cash flow positive?", "Who are the competitors?", "What do the recent headlines say?", "How has revenue grown?"];

function Answer({ m, onRetry }) {
    const r = m.res;
    const byId = useMemo(() => new Map((r?.sources || []).map((s) => [s.id, s])), [r]);
    if (m.state === "pending") return <p role="status" className="flex items-center gap-2 font-body text-table text-muted"><Loader2 size={14} className="animate-spin text-accent" aria-hidden="true" /> Searching the collected evidence…</p>;
    if (m.state === "error") return <p role="alert" className="flex flex-wrap items-center gap-3 font-body text-table">{m.error} <button type="button" className="btn" onClick={() => onRetry(m.id)}><RefreshCw size={12} aria-hidden="true" /> Retry</button></p>;
    if (!r.success && r.status === "invalid") return <p className="font-body text-table text-muted">{r.message}</p>;
    if (r.status === "refused") return <p role="note" data-status="refused" className="bg-surface2 p-3 font-body text-table">{r.answer.text}</p>;
    if (r.status === "no_evidence") return <p data-status="no_evidence" className="font-body text-table text-muted">{r.answer.text}</p>;
    if (r.status === "unavailable") return <p role="alert" data-status="unavailable" className="flex flex-wrap items-center gap-3 font-body text-table">{r.answer.text} <button type="button" className="btn" onClick={() => onRetry(m.id)}><RefreshCw size={12} aria-hidden="true" /> Retry</button></p>;
    return (
        <div data-status={r.status}>
            <ol className="space-y-2">
                {r.answer.claims.map((c, i) => (
                    <li key={i}>
                        <p className="font-body text-table">{c.text}</p>
                        <p className="mt-1 flex flex-wrap gap-1">{c.evidenceIds.map((id) => <EvidenceChip key={id} id={id} byId={byId} />)}</p>
                    </li>
                ))}
            </ol>
            <p className="mt-2 text-caption uppercase tracking-wider text-muted">AI-written from the collected evidence · {r.retrieval?.mode === "hybrid" ? "hybrid keyword + semantic retrieval" : "keyword retrieval"}{r.model ? ` · ${r.tier}:${r.model}` : ""}{r.rejected?.length ? ` · ${r.rejected.length} unsupported statement(s) removed` : ""}</p>
        </div>
    );
}

// Ask AI: full-page chat over this company's evidence and news. Citation chips open the evidence drawer.
export default function AskPanel({ ask, symbol }) {
    const { messages, ask: send, retry, clear } = ask;
    const [text, setText] = useState("");
    const end = useRef(null);
    useEffect(() => { end.current?.scrollIntoView?.({ block: "nearest" }); }, [messages]);
    const submit = (e) => { e.preventDefault(); if (text.trim()) { send(text); setText(""); } };
    return (
        <section aria-labelledby="ask-h" className="flex min-h-[28rem] flex-col" data-testid="ask-panel">
            <div className="mb-2 flex items-center justify-between gap-2">
                <h2 id="ask-h">Ask AI about {symbol}</h2>
                {messages.length > 0 && <button type="button" className="btn" onClick={clear}><Trash2 size={12} aria-hidden="true" /> Clear</button>}
            </div>
            <p className="mb-3 font-body text-meta text-muted">Answers use only the evidence and news collected for this company, and every statement cites its source. No buy/sell advice and no price predictions: see the Research tab for the rule-based verdict. Not financial advice.</p>
            <div className="flex-1 space-y-4" role="log" aria-live="polite" aria-label="Conversation" data-testid="ask-log">
                {messages.length === 0 && (
                    <div>
                        <p className="mb-2 text-meta uppercase tracking-wider text-muted">Suggested questions</p>
                        <div className="flex flex-wrap gap-2">{SUGGESTED.map((s) => <button key={s} type="button" className="btn normal-case tracking-normal" onClick={() => send(s)}>{s}</button>)}</div>
                    </div>
                )}
                {messages.map((m) => (
                    <div key={m.id} data-testid="ask-turn">
                        <p className="mb-1 text-table"><span className="mr-2 text-accent">Q</span><span className="font-body font-semibold">{m.question}</span></p>
                        <div className="pl-3"><Answer m={m} onRetry={retry} /></div>
                    </div>
                ))}
                <div ref={end} />
            </div>
            <form onSubmit={submit} className="mt-4 flex gap-2 pt-3">
                <label htmlFor="ask-input" className="sr-only">Your question</label>
                <input id="ask-input" value={text} onChange={(e) => setText(e.target.value)} maxLength={300} autoComplete="off" placeholder="Ask about margins, debt, cash flow, valuation, peers, headlines…"
                    className="min-w-0 flex-1 bg-surface2 px-3 py-1.5 font-body text-table text-ink placeholder:text-muted" />
                <button type="submit" className="btn btn-primary" disabled={!text.trim()}><Send size={13} aria-hidden="true" /> Ask</button>
            </form>
        </section>
    );
}
