import { FlaskConical, Square } from "lucide-react";
import ResearchChecklist from "./ResearchChecklist";
import RecommendationPanel from "./RecommendationPanel";
import VerdictBadge from "./VerdictBadge";
import { ErrorState } from "../common/States";

// Research tab: checklist while running (partial results appear as stages arrive), then the Recommendation.
export default function ResearchPanel({ research, symbol }) {
    const { status, stages, result, error, waking, reconnecting, start, cancel } = research;
    const running = status === "running";
    const early = stages.scorecard?.summary;
    return (
        <div className="space-y-4" data-testid="research-panel" data-status={status}>
            {status === "idle" && (
                <div className="panel p-4">
                    <h2 className="mb-2">Research {symbol}</h2>
                    <p className="mb-3 max-w-2xl font-body text-table text-muted">Collects profile, prices, financials, news and peers from Yahoo Finance and the web, builds a sourced evidence list, scores it with published rules, and writes an AI summary that is checked against the evidence. Takes about 10 to 30 seconds. Decision support, not financial advice.</p>
                    <button type="button" className="btn btn-primary" onClick={start}><FlaskConical size={13} aria-hidden="true" /> Run research</button>
                </div>
            )}
            {(running || (status === "done" && false)) && (
                <div className="panel p-4">
                    <div className="mb-2 flex items-center justify-between gap-2">
                        <h2>Research in progress</h2>
                        <button type="button" className="btn" onClick={cancel}><Square size={12} aria-hidden="true" /> Cancel</button>
                    </div>
                    {waking && <p role="status" className="mb-2 bg-surface2 px-3 py-1.5 font-body text-meta">Server is waking up, this can take up to a minute…</p>}
                    {reconnecting > 0 && <p role="status" className="mb-2 font-body text-meta text-muted">Connection lost, reconnecting (attempt {reconnecting})…</p>}
                    <ResearchChecklist stages={stages} running />
                    {early && (
                        <div className="mt-3 flex flex-wrap items-center gap-3 pt-3" data-testid="early-verdict">
                            <VerdictBadge verdict={early.verdict} size="sm" />
                            <span className="font-body text-meta text-muted">Rule-based result is ready; the narrative is still being written.</span>
                        </div>
                    )}
                </div>
            )}
            {status === "error" && (
                <div>
                    <ErrorState error={{ message: error?.message }} title={error?.code === "SYMBOL_NOT_FOUND" ? "Symbol not found" : "Research could not be completed"} onRetry={error?.code === "SYMBOL_NOT_FOUND" ? undefined : start} />
                    <div className="mt-3 panel p-4"><ResearchChecklist stages={stages} running={false} /></div>
                </div>
            )}
            {status === "done" && result && (
                <>
                    <details className="panel p-3" data-testid="research-steps">
                        <summary className="cursor-pointer text-meta uppercase tracking-wider text-muted">Research steps ({(result.meta.durationMs / 1000).toFixed(1)} s) · generated <time dateTime={result.generatedAt}>{new Date(result.generatedAt).toISOString().slice(0, 16).replace("T", " ")} UTC</time></summary>
                        <div className="mt-2"><ResearchChecklist stages={Object.fromEntries(result.meta.stages.map((s) => [s.stage, s]))} running={false} /></div>
                    </details>
                    <RecommendationPanel result={result} onRetry={start} retrying={running} />
                    <p className="text-right"><button type="button" className="btn" onClick={start}>Run again</button></p>
                </>
            )}
        </div>
    );
}
