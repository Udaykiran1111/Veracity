import { AlertTriangle, Check, Loader2, Circle, XCircle } from "lucide-react";
import { STAGES } from "../../hooks/useResearch";

const LABEL = { validated: "Symbol validated", profile: "Profile and ratios", prices: "Price and 1-year history", financials: "Financial statements", news: "News", peers: "Peers", evidence: "Evidence assembled", scorecard: "Rule scorecard", narrative: "AI narrative (checked against evidence)", done: "Done" };

function summaryText(e) {
    const s = e.summary || {};
    switch (e.stage) {
        case "validated": return [s.name, s.exchange].filter(Boolean).join(" · ");
        case "profile": return [s.sector, s.industry].filter(Boolean).join(" · ") || "no profile";
        case "prices": return `${s.dailyBars1Y ?? 0} daily bars`;
        case "financials": return `${s.incomeYears ?? 0}/${s.balanceYears ?? 0}/${s.cashflowYears ?? 0} years (income/balance/cash flow)`;
        case "news": return `${s.headlines ?? 0} headlines${s.sources?.length ? ` (${s.sources.join(", ")})` : ""}`;
        case "peers": return `${s.peers ?? 0} peers${s.matchLevel ? `, ${s.matchLevel}-level match` : ""}`;
        case "evidence": return `${s.items} items: ${s.ok} ok, ${s.unavailable} unavailable`;
        case "scorecard": return s.verdict || "";
        case "narrative": return s.status === "unavailable" || e.status === "unavailable" ? (s.reason || "unavailable") : `${s.claims} claims${s.rejected ? `, ${s.rejected} removed by checker` : ""}${s.cached ? " (cached)" : ""}${s.tier ? ` · ${s.tier}` : ""}`;
        default: return "";
    }
}

// Live step checklist: check / warning / spinner per stage with its real duration.
export default function ResearchChecklist({ stages, running }) {
    const firstPending = STAGES.find((s) => !stages[s]);
    return (
        <ol className="space-y-1" aria-label="Research steps" data-testid="research-checklist">
            {STAGES.map((s) => {
                const e = stages[s];
                const pending = !e;
                const active = running && pending && (s === firstPending || ["profile", "prices", "financials", "news", "peers"].includes(s) && !stages.evidence && stages.validated);
                const icon = e ? (e.status === "ok" ? <Check size={14} className="text-gain" aria-hidden="true" /> : e.status === "partial" ? <AlertTriangle size={14} className="text-accent" aria-hidden="true" /> : <XCircle size={14} className="text-loss" aria-hidden="true" />)
                    : active ? <Loader2 size={14} className="animate-spin text-accent" aria-hidden="true" /> : <Circle size={14} className="text-muted" aria-hidden="true" />;
                return (
                    <li key={s} data-stage={s} data-state={e ? e.status : active ? "running" : "pending"} className="flex items-baseline gap-2 border-b border-line/60 py-1 text-table">
                        <span className="mt-0.5 shrink-0">{icon}</span>
                        <span className={e ? "text-ink" : "text-muted"}>{LABEL[s]}</span>
                        <span className="sr-only">{e ? ` ${e.status}` : active ? " running" : " waiting"}</span>
                        {e && <span className="min-w-0 flex-1 truncate font-body text-meta text-muted">{summaryText(e)}</span>}
                        {e && <span className="tick ml-auto shrink-0 text-meta text-muted">{e.durationMs < 1000 ? `${e.durationMs} ms` : `${(e.durationMs / 1000).toFixed(1)} s`}</span>}
                    </li>
                );
            })}
        </ol>
    );
}
