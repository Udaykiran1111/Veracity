import { useMemo } from "react";
import { AlertTriangle, RefreshCw } from "lucide-react";
import VerdictBadge from "./VerdictBadge";
import { useEvidenceDrawer } from "../evidence/evidenceCtx";
import { formatEvidence } from "../../lib/evidence";
import { fmtNum } from "../../lib/format";

const CAT_LABEL = { momentum: "Price trend (descriptive)" };
const catName = (c) => CAT_LABEL[c] || c;
const SIGNAL = { 1: ["▲ +1", "text-gain"], 0: ["– 0", "text-muted"], "-1": ["▼ −1", "text-loss"] };

export function EvidenceChip({ id, byId }) {
    const drawer = useEvidenceDrawer();
    const e = byId.get(id);
    return (
        <button type="button" data-evidence-chip={id} onClick={() => drawer.open(e ? { ...e, provider: "yahoo" } : { id, label: id, status: "unavailable", reason: "Evidence item not found" })}
            className="num bg-surface2 px-1.5 py-0.5 text-[10.5px] text-muted hover:text-ink" title="Open evidence details">{id}</button>
    );
}

function CategoryBars({ categories }) {
    return (
        <ul className="space-y-1.5" aria-label="Category scores" data-testid="category-bars">
            {Object.entries(categories).map(([c, v]) => {
                const s = v.score;
                return (
                    <li key={c} className="grid grid-cols-[9.5rem_1fr_3.5rem] items-center gap-2 text-meta sm:grid-cols-[13rem_1fr_4rem]">
                        <span className="truncate uppercase tracking-wider text-muted">{catName(c)} <span className="text-[10px]">({Math.round(v.weight * 100)}%)</span></span>
                        <span className="relative h-2.5 bg-surface2" role="img" aria-label={s === null ? "No score" : `Score ${fmtNum(s, 2)} on a scale of minus one to plus one`}>
                            <span className="absolute inset-y-0 left-1/2 w-px bg-line" />
                            {s !== null && <span className={`absolute inset-y-0 ${s >= 0 ? "left-1/2 bg-gain" : "right-1/2 bg-loss"}`} style={{ width: `${Math.abs(s) * 50}%` }} />}
                        </span>
                        <span className={`tick text-right ${s === null ? "text-muted" : s > 0 ? "text-gain" : s < 0 ? "text-loss" : "text-muted"}`}>{s === null ? "n/a" : `${s > 0 ? "▲ +" : s < 0 ? "▼ −" : "– "}${fmtNum(Math.abs(s), 2)}`}</span>
                    </li>
                );
            })}
        </ul>
    );
}

export default function RecommendationPanel({ result, onRetry, retrying }) {
    const { scorecard: sc, evidence, narrative } = result;
    const byId = useMemo(() => new Map(evidence.items.map((i) => [i.id, i])), [evidence]);
    const caveats = [...(sc.caveats || []), ...(sc.notes || [])];
    if (evidence.isBank) caveats.push("Bank / insurer: EBITDA, debt and liquidity rules do not apply and were removed (they do not reduce confidence).");
    if (evidence.currency && evidence.financialCurrency && evidence.currency !== evidence.financialCurrency) caveats.push(`Statements are in ${evidence.financialCurrency} but the share price is in ${evidence.currency}. Nothing is converted; cross-currency ratios were skipped.`);
    const c = sc.confidence;
    return (
        <div className="space-y-5" data-testid="recommendation">
            <section aria-labelledby="rec-h" className="panel p-4">
                <h2 id="rec-h" className="mb-3">Recommendation</h2>
                <div className="flex flex-wrap items-center gap-x-6 gap-y-3">
                    <VerdictBadge verdict={sc.verdict} />
                    <div>
                        <p className="text-meta uppercase tracking-wider text-muted">Confidence</p>
                        <p className="text-lg"><span className="tick font-semibold">{c.value === null ? "n/a" : fmtNum(c.value, 2)}</span> <span className="text-meta uppercase tracking-wider text-accent">{c.label}</span></p>
                        <p className="text-caption text-muted"><span className="tick">{c.completeness === null ? "—" : fmtNum(c.completeness, 2)}</span> data completeness × <span className="tick">{c.agreement === null ? "—" : fmtNum(c.agreement, 2)}</span> rule agreement</p>
                    </div>
                    <div>
                        <p className="text-meta uppercase tracking-wider text-muted">Score</p>
                        <p className="tick text-lg">{sc.score === null ? "n/a" : `${sc.score > 0 ? "+" : ""}${fmtNum(sc.score, 2)}`}</p>
                    </div>
                </div>
                <p className="mt-3 font-body text-meta text-muted">{sc.subtitle || "Rule-based score on historical data"}. Not financial advice; no price predictions. BUY ≥ +0.35, AVOID ≤ −0.25 on a scale of −1 to +1.</p>
            </section>

            <section aria-labelledby="cat-h" className="panel p-4">
                <h2 id="cat-h" className="mb-2">Category scores</h2>
                <CategoryBars categories={sc.categories} />
                <p className="mt-2 font-body text-caption text-muted">Price trend describes the past trend, not a forecast.</p>
            </section>

            {caveats.length > 0 && (
                <section aria-labelledby="cav-h" className="panel p-4">
                    <h2 id="cav-h" className="mb-2 flex items-center gap-1.5"><AlertTriangle size={13} className="text-accent" aria-hidden="true" /> Caveats</h2>
                    <ul className="list-disc space-y-1 pl-5 font-body text-table">{caveats.map((t, i) => <li key={i}>{t}</li>)}</ul>
                </section>
            )}

            <section aria-labelledby="nar-h" className="panel p-4">
                <h2 id="nar-h" className="mb-1">Narrative</h2>
                {narrative.status === "unavailable" ? (
                    <div role="alert" className="flex flex-wrap items-center gap-3 font-body text-table" data-testid="narrative-unavailable">
                        <span>Narrative unavailable. {narrative.reason || ""} The verdict above is rule-based and unaffected.</span>
                        {onRetry && <button type="button" className="btn" disabled={retrying} onClick={onRetry}><RefreshCw size={13} aria-hidden="true" /> Retry narrative</button>}
                    </div>
                ) : (
                    <>
                        <p className="mb-2 text-caption uppercase tracking-wider text-accent">AI-written, grounded in evidence{narrative.model ? <span className="text-muted"> · {narrative.tier}:{narrative.model}{narrative.cached ? " · cached" : ""}</span> : null}</p>
                        <ol className="space-y-2.5" data-testid="narrative-claims">
                            {narrative.claims.map((cl, i) => (
                                <li key={i} className="border-b border-line/60 pb-2">
                                    <p className="font-body text-table">{cl.text}</p>
                                    <p className="mt-1 flex flex-wrap gap-1">{cl.evidenceIds.map((id) => <EvidenceChip key={id} id={id} byId={byId} />)}</p>
                                </li>
                            ))}
                        </ol>
                        {narrative.rejected?.length > 0 && <p className="mt-2 font-body text-caption text-muted">{narrative.rejected.length} generated statement(s) were removed because they were not supported by the evidence.</p>}
                    </>
                )}
            </section>

            <section aria-labelledby="rules-h" className="panel p-4">
                <h2 id="rules-h" className="mb-2">Rules</h2>
                <div className="scroll-x relative" role="region" aria-label="Rules table" tabIndex={0}>
                    <table className="w-full min-w-max border-separate border-spacing-0 text-table" data-testid="rules-table">
                        <thead className="bg-surface2 text-meta uppercase tracking-wider text-muted"><tr>
                            <th scope="col" className="sticky left-0 z-10 bg-surface2 px-2 py-1.5 text-left">Rule</th><th scope="col" className="px-2 py-1.5 text-right">Value</th><th scope="col" className="px-2 py-1.5 text-right">Signal</th><th scope="col" className="px-2 py-1.5 text-left">Evidence</th>
                        </tr></thead>
                        <tbody>
                            {sc.rules.map((r) => {
                                const sig = r.signal === null ? [r.band.replace("_", " "), "text-muted"] : SIGNAL[String(r.signal)];
                                const ev = byId.get(r.evidenceIds[0]);
                                return (
                                    <tr key={r.id} data-rule={r.id}>
                                        <th scope="row" className="sticky left-0 z-10 w-[11rem] max-w-[11rem] border-t border-line/60 bg-surface px-2 py-1.5 text-left text-meta font-normal"><span className="tick text-muted">{r.id}</span> {r.label}</th>
                                        <td className="whitespace-nowrap border-t border-line/60 px-2 py-1.5 text-right">{r.value === null ? "—" : formatEvidence({ ...ev, value: r.value, status: "ok" })}</td>
                                        <td className={`whitespace-nowrap border-t border-line/60 px-2 py-1.5 text-right ${sig[1]}`}>{sig[0]}</td>
                                        <td className="border-t border-line/60 px-2 py-1.5">{r.evidenceIds.map((id) => <EvidenceChip key={id} id={id} byId={byId} />)}{r.reason ? <span className="ml-1 font-body text-caption text-muted">{r.reason.slice(0, 80)}</span> : null}</td>
                                    </tr>
                                );
                            })}
                        </tbody>
                    </table>
                </div>
            </section>
        </div>
    );
}
