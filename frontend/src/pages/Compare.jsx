import { useMemo, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { useQueries, useQuery } from "@tanstack/react-query";
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis, ReferenceLine } from "recharts";
import { X, Plus } from "lucide-react";
import { getJson } from "../lib/api";
import { RANGES } from "../components/chart/chartData";
import { mergeSeries, parseSymbols, toPercent } from "../lib/compare";
import { formatMetric } from "../lib/formatMetric";
import { fmtPrice, fmtSignedPct, fmtNum, dirClass, dirArrow, fmtDateTime, isNum } from "../lib/format";
import { EmptyState, ErrorState, Skeleton } from "../components/common/States";

const COLORS = ["rgb(var(--accent))", "rgb(var(--focus))", "rgb(var(--gain))"];
const DASH = ["0", "6 3", "2 2"];        // different dash per series: colour is never the only cue
const ROWS = [
    ["Price", "price"], ["Change today", "changePercent"], ["Market cap", "marketCap"], ["P/E ratio (TTM)", "peTTM"], ["Forward P/E", "forwardPE"], ["EPS (TTM)", "epsTTM"],
    ["Price / book", "priceToBook"], ["Dividend yield", "dividendYield"], ["Beta", "beta"], ["Revenue (TTM)", "revenueTTM"], ["EBITDA (TTM)", "ebitdaTTM"], ["Avg. volume (3M)", "averageVolume"]
];

function Picker({ onAdd, disabled }) {
    const [text, setText] = useState("");
    const q = text.trim();
    const s = useQuery({ queryKey: ["search", q], queryFn: () => getJson("/api/company/search", { q }), enabled: q.length >= 1, staleTime: 300_000 });
    const results = (s.data?.results || []).slice(0, 5);
    return (
        <div className="relative">
            <label htmlFor="cmp-add" className="sr-only">Add a company to compare</label>
            <div className="flex gap-2">
                <input id="cmp-add" value={text} onChange={(e) => setText(e.target.value)} disabled={disabled} placeholder={disabled ? "Maximum 3 companies" : "Add company or ticker…"} autoComplete="off"
                    onKeyDown={(e) => { if (e.key === "Enter" && q) { e.preventDefault(); onAdd((results[0]?.symbol || q).toUpperCase()); setText(""); } }}
                    className="w-60 bg-surface2 px-2.5 py-1.5 font-body text-table disabled:opacity-60" />
                <button type="button" className="btn" disabled={disabled || !q} onClick={() => { onAdd((results[0]?.symbol || q).toUpperCase()); setText(""); }}><Plus size={13} aria-hidden="true" /> Add</button>
            </div>
            {q && results.length > 0 && !disabled && (
                <ul className="absolute z-20 mt-1 w-80 bg-surface2 shadow-lg" aria-label="Suggestions">
                    {results.map((r) => <li key={r.symbol}><button type="button" className="flex w-full justify-between gap-2 px-2.5 py-1.5 text-left text-table hover:bg-surface" onClick={() => { onAdd(r.symbol); setText(""); }}><span className="tick font-semibold">{r.symbol}</span><span className="truncate font-body text-muted">{r.name}</span></button></li>)}
                </ul>
            )}
        </div>
    );
}

export default function Compare() {
    const [params, setParams] = useSearchParams();
    const navigate = useNavigate();
    const symbols = useMemo(() => parseSymbols(params.get("symbols")), [params]);
    const [range, setRange] = useState("1Y");
    const setSymbols = (list) => navigate(`/compare?symbols=${list.join(",")}`, { replace: true });
    void setParams;

    const charts = useQueries({ queries: symbols.map((s) => ({ queryKey: ["chart", s, range], queryFn: async () => (await getJson(`/api/stocks/${encodeURIComponent(s)}/chart`, { range })).data, staleTime: 300_000, retry: 1 })) });
    const stats = useQueries({ queries: symbols.map((s) => ({ queryKey: ["stats", s], queryFn: () => getJson(`/api/stocks/${encodeURIComponent(s)}/stats`), staleTime: 30_000, retry: 1 })) });

    const { rows, failed } = useMemo(() => {
        const by = {}, bad = [];
        symbols.forEach((s, i) => { const d = charts[i]?.data; if (d?.points?.length) by[s] = toPercent(d.points); else if (charts[i]?.isError || charts[i]?.data) bad.push(s); });
        return { rows: Object.keys(by).length ? mergeSeries(by) : [], failed: bad };
    }, [charts, symbols]);
    const pending = charts.some((c) => c.isPending);
    const intraday = range === "1D" || range === "5D";
    const fmtX = (t) => new Date(t).toLocaleDateString("en-US", { month: "short", day: "numeric", ...(range === "5Y" || range === "MAX" ? { year: "2-digit" } : {}) });
    const lastVals = symbols.map((s) => { const r = [...rows].reverse().find((x) => isNum(x[s])); return r ? r[s] : null; });

    return (
        <div className="space-y-4" data-testid="compare-page">
            <h1 className="text-xl font-semibold uppercase tracking-wider">Compare</h1>
            <div className="panel flex flex-wrap items-center gap-3 p-3">
                <ul className="flex flex-wrap gap-2" aria-label="Companies being compared">
                    {symbols.map((s, i) => (
                        <li key={s} className="chip normal-case"><span className="inline-block h-2 w-4" style={{ background: COLORS[i], borderTop: `2px ${DASH[i] === "0" ? "solid" : "dashed"} ${COLORS[i]}` }} aria-hidden="true" /><Link to={`/stock/${encodeURIComponent(s)}`} className="tick font-semibold text-ink hover:underline">{s}</Link>
                            <button type="button" aria-label={`Remove ${s}`} className="text-muted hover:text-ink" onClick={() => setSymbols(symbols.filter((x) => x !== s))}><X size={12} aria-hidden="true" /></button></li>
                    ))}
                </ul>
                <Picker onAdd={(s) => setSymbols(parseSymbols([...symbols, s].join(",")))} disabled={symbols.length >= 3} />
            </div>

            {symbols.length < 2 ? <EmptyState title="Pick at least two companies" reason="Add companies above, or open a stock page and use its Compare button." /> : (
                <>
                    <section className="panel p-3 sm:p-4" aria-labelledby="cmp-ch">
                        <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                            <h2 id="cmp-ch">Performance, % change from the start of the range</h2>
                            <div role="group" aria-label="Range" className="flex flex-wrap gap-1">{RANGES.map((r) => <button key={r} type="button" aria-pressed={range === r} onClick={() => setRange(r)} className={`px-2 py-1 text-meta num ${range === r ? "font-semibold text-accent underline decoration-2 underline-offset-[5px]" : "text-muted hover:text-ink"}`}>{r}</button>)}</div>
                        </div>
                        {pending ? <Skeleton className="h-80 w-full" /> : rows.length === 0 ? <ErrorState error={{ message: "No price history came back for these symbols." }} title="Chart unavailable" /> : (
                            <div role="img" aria-label={`Percent change comparison over ${range}: ${symbols.map((s, i) => `${s} ${isNum(lastVals[i]) ? fmtSignedPct(lastVals[i]) : "no data"}`).join(", ")}`} className="h-80 w-full" data-testid="compare-chart">
                                <ResponsiveContainer width="100%" height="100%" debounce={50}>
                                    <LineChart data={rows} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
                                        <CartesianGrid stroke="rgb(var(--border))" strokeOpacity={0.5} vertical={false} />
                                        <XAxis dataKey="t" type="number" scale="time" domain={["dataMin", "dataMax"]} tickFormatter={fmtX} minTickGap={50} axisLine={false} tickLine={false} tick={{ fontSize: 10, fill: "rgb(var(--text-muted))" }} />
                                        <YAxis orientation="right" width={52} tickFormatter={(v) => `${fmtNum(v, 0)}%`} axisLine={false} tickLine={false} tick={{ fontSize: 10, fill: "rgb(var(--text-muted))" }} />
                                        <ReferenceLine y={0} stroke="rgb(var(--text-muted))" strokeDasharray="4 4" />
                                        <Tooltip isAnimationActive={false} labelFormatter={(t) => (intraday ? fmtDateTime(t, "UTC") : new Date(t).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" }))} formatter={(v, n) => [isNum(v) ? fmtSignedPct(v) : "—", n]} contentStyle={{ border: 0, background: "rgb(var(--surface-2))", fontFamily: "IBM Plex Mono", fontSize: 11 }} />
                                        <Legend verticalAlign="top" height={24} wrapperStyle={{ fontSize: 11 }} />
                                        {symbols.map((s, i) => <Line key={s} dataKey={s} name={s} type="monotone" stroke={COLORS[i]} strokeDasharray={DASH[i]} strokeWidth={2} dot={false} connectNulls isAnimationActive={false} />)}
                                    </LineChart>
                                </ResponsiveContainer>
                            </div>
                        )}
                        {failed.length > 0 && <p role="note" className="mt-2 font-body text-meta text-muted">No price history for {failed.join(", ")}: Data unavailable.</p>}
                        <p className="mt-2 font-body text-caption text-muted">Each line starts at 0% at the first close of the selected range. Timestamps of different exchanges are merged; a closed market keeps its last value. Past performance only; not financial advice.</p>
                    </section>

                    <section className="panel p-3 sm:p-4" aria-labelledby="cmp-st">
                        <h2 id="cmp-st" className="mb-2">Side by side</h2>
                        <div className="scroll-x relative" role="region" aria-label="Comparison table" tabIndex={0}>
                            <table className="w-full min-w-max border-separate border-spacing-0 text-table" data-testid="compare-table">
                                <thead className="bg-surface2 text-meta uppercase tracking-wider text-muted"><tr>
                                    <th scope="col" className="sticky left-0 z-10 bg-surface2 px-2 py-1.5 text-left">Metric</th>
                                    {symbols.map((s, i) => <th key={s} scope="col" className="px-2 py-1.5 text-right"><Link to={`/stock/${encodeURIComponent(s)}`} className="tick text-ink hover:underline">{s}</Link><span className="block text-caption normal-case text-muted">{stats[i]?.data?.data?.name || ""}</span></th>)}
                                </tr></thead>
                                <tbody>
                                    <tr><th scope="row" className="sticky left-0 z-10 w-36 border-t border-line/60 bg-surface px-2 py-1.5 text-left text-meta font-normal text-muted">Currency</th>{symbols.map((s, i) => <td key={s} className="border-t border-line/60 px-2 py-1.5 text-right">{stats[i]?.data?.data?.currency || "—"}</td>)}</tr>
                                    {ROWS.map(([label, key]) => (
                                        <tr key={key}>
                                            <th scope="row" className="sticky left-0 z-10 w-36 border-t border-line/60 bg-surface px-2 py-1.5 text-left text-meta font-normal text-muted">{label}</th>
                                            {symbols.map((s, i) => {
                                                const d = stats[i]?.data?.data; const m = d?.metrics?.[key];
                                                if (stats[i]?.isPending) return <td key={s} className="border-t border-line/60 px-2 py-1.5 text-right text-muted">…</td>;
                                                if (!d) return <td key={s} className="border-t border-line/60 px-2 py-1.5 text-right text-muted">Data unavailable</td>;
                                                const noVal = !m || !isNum(m.value);
                                                const idx = d.quoteType === "INDEX";
                                                const txt = key === "changePercent" ? (noVal ? null : <span className={dirClass(m.value)}><span aria-hidden="true">{dirArrow(m.value)}</span> {fmtSignedPct(m.value)}</span>)
                                                    : key === "price" && !noVal ? (idx ? fmtNum(m.value) : fmtPrice(m.value, d.currency)) : !noVal ? formatMetric(m, d.currency) : null;
                                                return <td key={s} className="whitespace-nowrap border-t border-line/60 px-2 py-1.5 text-right">{txt ?? <span className="text-muted">Data unavailable</span>}</td>;
                                            })}
                                        </tr>
                                    ))}
                                </tbody>
                            </table>
                        </div>
                        <p className="mt-2 font-body text-caption text-muted">“Data unavailable” = the provider returned no value. Amounts are in each company's own currency and are not converted. Source: Yahoo Finance.</p>
                    </section>
                </>
            )}
        </div>
    );
}
