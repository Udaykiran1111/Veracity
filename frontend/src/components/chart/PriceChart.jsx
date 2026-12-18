import { useState } from "react";
import { Bar, ComposedChart, Area, ResponsiveContainer, Tooltip, XAxis, YAxis, ReferenceLine } from "recharts";
import { RANGES, useChart } from "./chartData";
import { currencySymbol, fmtDateTime, fmtNum, fmtVolume, fmtSignedPct, isNum, tzAbbr } from "../../lib/format";
import { ErrorState, Skeleton } from "../common/States";

function label(iso, range, tz) {
    const d = new Date(iso);
    const o = { timeZone: tz || undefined };
    if (range === "1D") return d.toLocaleTimeString("en-US", { ...o, hour: "numeric", minute: "2-digit" });
    if (range === "5D") return d.toLocaleDateString("en-US", { ...o, weekday: "short" });
    if (range === "5Y" || range === "MAX") return d.toLocaleDateString("en-US", { ...o, month: "short", year: "numeric" });
    return d.toLocaleDateString("en-US", { ...o, month: "short", day: "numeric" });
}

// Candlestick drawn as a custom Bar shape over the [low, high] range.
function Candle({ x, y, width, height, payload }) {
    const { o, c, h, l } = payload;
    if (![o, c, h, l].every(isNum) || h === l) return null;
    const up = c >= o;
    const color = up ? "rgb(var(--gain))" : "rgb(var(--loss))";
    const px = (v) => y + ((h - v) / (h - l)) * height;
    const cx = x + width / 2, bw = Math.max(1, width * 0.7);
    const top = px(Math.max(o, c)), bot = px(Math.min(o, c));
    return (
        <g stroke={color} fill={color}>
            <line x1={cx} x2={cx} y1={y} y2={y + height} strokeWidth={1} />
            <rect x={cx - bw / 2} y={top} width={bw} height={Math.max(1, bot - top)} fill={up ? "none" : color} strokeWidth={1.2} />
        </g>
    );
}

function Tip({ active, payload, sym, range, tz, cur }) {
    if (!active || !payload?.length) return null;
    const p = payload[0].payload;
    return (
        <div className="rounded-md bg-surface2 p-2 text-meta shadow-lg">
            <p className="mb-1 text-muted">{range === "1D" || range === "5D" ? fmtDateTime(p.t, tz) : new Date(p.t).toLocaleDateString("en-US", { timeZone: tz || undefined, month: "short", day: "numeric", year: "numeric" })}</p>
            <dl className="num grid grid-cols-[auto_auto] gap-x-3">
                {[["Close", p.c], ["Open", p.o], ["High", p.h], ["Low", p.l]].map(([k, v]) => (<div key={k} className="contents"><dt className="text-muted">{k}</dt><dd className="m-0 text-right">{isNum(v) ? `${sym}${fmtNum(v, 2, cur)}` : "—"}</dd></div>))}
                <dt className="text-muted">Volume</dt><dd className="m-0 text-right">{fmtVolume(p.v, cur)}</dd>
            </dl>
        </div>
    );
}

// Interactive price chart: 8 ranges, line/candle toggle, volume bars, crosshair tooltip, "view as table" for screen readers.
export default function PriceChart({ symbol, currency, range, onRangeChange, height = 340, title = "Price" }) {
    const [localRange, setLocalRange] = useState("1M");
    const [mode, setMode] = useState("line");
    const [table, setTable] = useState(false);
    const r = range ?? localRange;
    const setR = onRangeChange ?? setLocalRange;
    const q = useChart(symbol, r);
    const chart = q.data;
    const cur = chart?.currency || currency;
    const isIndex = String(symbol).startsWith("^");   // index levels are points, never money
    const sym = isIndex ? "" : currencySymbol(cur);
    const fx = (v) => fmtNum(v, 2, isIndex ? null : cur);
    const pts = chart?.points || [];
    const data = pts.map((p) => ({ ...p, lbl: label(p.t, r, chart?.timezone), range: [p.l ?? p.c, p.h ?? p.c] }));
    const first = pts[0]?.c, last = pts[pts.length - 1]?.c;
    const base = r === "1D" && isNum(chart?.previousClose) ? chart.previousClose : first;
    const up = isNum(last) && isNum(base) ? last >= base : true;
    const color = up ? "rgb(var(--gain))" : "rgb(var(--loss))";
    const maxVol = pts.reduce((m, p) => (isNum(p.v) && p.v > m ? p.v : m), 0);
    const pct = isNum(last) && isNum(base) && base ? ((last - base) / base) * 100 : null;
    const hi = pts.length ? Math.max(...pts.map((p) => (isNum(p.h) ? p.h : p.c))) : null;
    const lo = pts.length ? Math.min(...pts.map((p) => (isNum(p.l) ? p.l : p.c))) : null;

    return (
        <section className="panel p-3 sm:p-4" aria-label={`${title} chart`}>
            <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                <div role="tablist" aria-label="Chart range" className="flex flex-wrap gap-1">
                    {RANGES.map((x) => (
                        <button key={x} type="button" role="tab" aria-selected={r === x} onClick={() => setR(x)}
                            className={`rounded-md px-2.5 py-1 text-meta num ${r === x ? "font-semibold text-accent underline decoration-2 underline-offset-[5px]" : "text-muted hover:bg-surface2 hover:text-ink"}`}>{x}</button>
                    ))}
                </div>
                <div className="flex items-center gap-1.5">
                    <div role="group" aria-label="Chart type" className="flex overflow-hidden rounded-md">
                        {["line", "candle"].map((m) => (
                            <button key={m} type="button" aria-pressed={mode === m} onClick={() => setMode(m)} className={`px-2.5 py-1 text-meta capitalize ${mode === m ? "bg-surface2 text-ink" : "text-muted hover:text-ink"}`}>{m}</button>
                        ))}
                    </div>
                    <button type="button" className="btn px-2 py-1 text-meta" aria-pressed={table} onClick={() => setTable((t) => !t)}>{table ? "Hide table" : "View as table"}</button>
                </div>
            </div>

            <div style={{ height }} className="w-full">
                {q.isPending ? <Skeleton className="h-full w-full" />
                    : q.isError ? <ErrorState error={q.error} onRetry={() => q.refetch()} title="Chart unavailable" className="h-full" />
                        : (
                            <div role="img" aria-label={`${symbol} price chart, ${r}. Last ${sym}${fx(last)}${isIndex ? " points" : ""}. ${isNum(pct) ? `Change ${fmtSignedPct(pct)} over the range.` : ""}`} className="h-full w-full">
                                <ResponsiveContainer width="100%" height="100%" debounce={50}>
                                    <ComposedChart data={data} margin={{ top: 8, right: 4, left: 0, bottom: 0 }}>
                                        <defs><linearGradient id={`g-${symbol}`} x1="0" y1="0" x2="0" y2="1"><stop offset="5%" stopColor={color} stopOpacity={0.25} /><stop offset="95%" stopColor={color} stopOpacity={0} /></linearGradient></defs>
                                        <XAxis dataKey="lbl" axisLine={false} tickLine={false} minTickGap={48} tick={{ fontSize: 10, fill: "rgb(var(--text-muted))" }} />
                                        <YAxis yAxisId="p" orientation="right" domain={["auto", "auto"]} axisLine={false} tickLine={false} width={58} tick={{ fontSize: 10, fill: "rgb(var(--text-muted))" }} tickFormatter={fx} />
                                        <YAxis yAxisId="v" hide domain={[0, maxVol ? maxVol * 4 : 1]} />
                                        <Tooltip content={<Tip sym={sym} range={r} tz={chart?.timezone} cur={isIndex ? null : cur} />} cursor={{ stroke: "rgb(var(--text-muted))", strokeDasharray: "3 3" }} isAnimationActive={false} />
                                        {r === "1D" && isNum(chart?.previousClose) && <ReferenceLine yAxisId="p" y={chart.previousClose} stroke="rgb(var(--text-muted))" strokeDasharray="4 4" />}
                                        <Bar yAxisId="v" dataKey="v" fill="rgb(var(--text-muted))" fillOpacity={0.3} isAnimationActive={false} />
                                        {mode === "line"
                                            ? <Area yAxisId="p" type="monotone" dataKey="c" stroke={color} strokeWidth={2} fill={`url(#g-${symbol})`} dot={false} isAnimationActive={false} connectNulls />
                                            : <Bar yAxisId="p" dataKey="range" shape={<Candle />} isAnimationActive={false} />}
                                    </ComposedChart>
                                </ResponsiveContainer>
                            </div>
                        )}
            </div>

            {chart && (
                <p className="mt-2 flex flex-wrap justify-between gap-x-4 gap-y-1 text-caption text-muted">
                    <span>{r === "1D" ? "Prev. close" : "Range start"} <span className="num text-ink">{isNum(base) ? `${sym}${fx(base)}` : "—"}</span> · High <span className="num text-ink">{isNum(hi) ? `${sym}${fx(hi)}` : "—"}</span> · Low <span className="num text-ink">{isNum(lo) ? `${sym}${fx(lo)}` : "—"}</span></span>
                    <span>{isIndex ? "Index points · " : ""}{chart.interval} bars · {chart.source} · {pts.length} points{chart.timezone ? ` · times in ${tzAbbr(chart.timezone)}` : ""}</span>
                </p>
            )}
            {table && pts.length > 0 && (
                <div className="mt-2 max-h-56 overflow-auto rounded">
                    <table className="w-full text-table"><caption className="sr-only">{symbol} price data, latest 25 points</caption>
                        <thead className="sticky top-0 bg-surface2 text-left text-meta text-muted"><tr><th scope="col" className="px-2 py-1">Time</th><th scope="col" className="num px-2 py-1 text-right">Open</th><th scope="col" className="num px-2 py-1 text-right">High</th><th scope="col" className="num px-2 py-1 text-right">Low</th><th scope="col" className="num px-2 py-1 text-right">Close</th><th scope="col" className="num px-2 py-1 text-right">Volume</th></tr></thead>
                        <tbody>{pts.slice(-25).reverse().map((p) => (<tr key={p.t} className="border-t border-line/60"><td className="px-2 py-1">{fmtDateTime(p.t, chart.timezone)}</td>{[p.o, p.h, p.l, p.c].map((v, i) => <td key={i} className="num px-2 py-1 text-right">{isNum(v) ? fx(v) : "—"}</td>)}<td className="num px-2 py-1 text-right">{fmtVolume(p.v, cur)}</td></tr>))}</tbody>
                    </table>
                </div>
            )}
        </section>
    );
}
