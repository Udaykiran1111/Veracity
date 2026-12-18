import Metric from "../common/Metric";
import { fmtPrice, isNum } from "../../lib/format";
import { peState } from "../../lib/peState";

// Index levels are points: drop the currency from every metric.
const asPoints = (metrics) => Object.fromEntries(Object.entries(metrics).map(([k, v]) => [k, v && v.unit === "currency" ? { ...v, unit: "number", currency: null } : v]));

const range = (lo, hi, cur) => (isNum(lo) && isNum(hi) ? `${fmtPrice(lo, cur)} – ${fmtPrice(hi, cur)}` : undefined);

export default function KeyStats({ stats, live }) {
    const idx = stats.quoteType === "INDEX";
    const m = idx ? asPoints(stats.metrics) : stats.metrics, cur = idx ? null : stats.currency;
    const pe = peState(m.peTTM, m.epsTTM, cur);
    const lv = live && !live.unavailable ? live : null;
    const ov = (key, liveKey) => (lv && isNum(lv[liveKey]) ? { ...m[key], value: lv[liveKey], source: "yahoo.quote (live)" } : m[key]);
    const dayLo = ov("dayLow", "dayLow"), dayHi = ov("dayHigh", "dayHigh");
    return (
        <section className="panel p-4" aria-labelledby="ks-h">
            <h2 id="ks-h" className="mb-2">Key statistics</h2>
            <div className="grid gap-x-8 sm:grid-cols-2 lg:grid-cols-3">
                <dl>
                    <Metric label="Previous close" metric={ov("previousClose", "previousClose")} currency={cur} />
                    <Metric label="Open" metric={ov("open", "open")} currency={cur} />
                    <Metric label="Day range" metric={{ ...dayLo, source: "yahoo.quote" }} display={range(dayLo.value, dayHi.value, cur)} currency={cur} />
                    <Metric label="52-week range" metric={m.yearLow} display={range(m.yearLow.value, m.yearHigh.value, cur)} currency={cur} />
                    <Metric label="Volume" metric={ov("volume", "volume")} currency={stats.currency} />
                    <Metric label="Avg. volume (3M)" metric={m.averageVolume} currency={stats.currency} />
                </dl>
                <dl>
                    <Metric label="Market cap" metric={m.marketCap} currency={cur} compact />
                    <Metric label="P/E ratio (TTM)" metric={pe ? pe.metric : m.peTTM} display={pe?.display} />
                    <Metric label="Forward P/E" metric={m.forwardPE} />
                    <Metric label="EPS (TTM)" metric={m.epsTTM} currency={cur} />
                    <Metric label="Price / book" metric={m.priceToBook} />
                    <Metric label="Beta" metric={m.beta} />
                </dl>
                <dl>
                    <Metric label="Dividend yield" metric={m.dividendYield} />
                    <Metric label="Dividend rate" metric={m.dividendRate} currency={cur} />
                    <Metric label="Revenue (TTM)" metric={m.revenueTTM} currency={stats.financialCurrency || cur} compact />
                    <Metric label="EBITDA (TTM)" metric={m.ebitdaTTM} currency={stats.financialCurrency || cur} compact />
                    <Metric label="Shares outstanding" metric={m.sharesOutstanding} currency={stats.currency} />
                </dl>
            </div>
            <p className="mt-2 text-caption text-muted">“—” = Data unavailable (the provider has no value for it). “N/M” = not meaningful: the inputs exist but the ratio has no useful value, e.g. P/E when earnings are negative. Click a number for its source.</p>
        </section>
    );
}
