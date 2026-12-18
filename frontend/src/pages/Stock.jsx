import { useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { getJson } from "../lib/api";
import useLiveQuotes from "../hooks/useLiveQuotes";
import useWatchlist from "../hooks/useWatchlist";
import useHotkeys from "../hooks/useHotkeys";
import PriceChart from "../components/chart/PriceChart";
import { RANGES } from "../components/chart/chartData";
import QuoteHeader from "../components/stock/QuoteHeader";
import KeyStats from "../components/stock/KeyStats";
import FinancialsTable from "../components/stock/FinancialsTable";
import AboutPanel from "../components/stock/AboutPanel";
import StockNews from "../components/stock/StockNews";
import Similar from "../components/stock/Similar";
import ResearchPanel from "../components/research/ResearchPanel";
import AskPanel from "../components/ask/AskPanel";
import useAsk from "../hooks/useAsk";
import ReportPanel from "../components/report/ReportPanel";
import useResearch from "../hooks/useResearch";
import { EvidenceMeta } from "../components/evidence/evidenceCtx";
import { EmptyState, ErrorState, PartialNote, Skeleton } from "../components/common/States";

const TABS = [["overview", "Overview"], ["financials", "Financials"], ["news", "News"], ["similar", "Peers"], ["research", "Research"], ["ask", "Ask AI"], ["report", "Report"]];

// keyed by symbol so per-symbol state (research run) resets when the route changes
export default function Stock() {
    const { symbol } = useParams();
    return <StockPage key={symbol.toUpperCase()} symbol={symbol.toUpperCase()} />;
}

function StockPage({ symbol }) {
    const [params, setParams] = useSearchParams();
    const tab = TABS.some(([k]) => k === params.get("tab")) ? params.get("tab") : "overview";
    const [range, setRange] = useState("1D");
    const { has, toggle } = useWatchlist();
    const research = useResearch(symbol);
    const ask = useAsk(symbol);

    const statsQ = useQuery({ queryKey: ["stats", symbol], queryFn: () => getJson(`/api/stocks/${encodeURIComponent(symbol)}/stats`), refetchInterval: 60_000, staleTime: 30_000 });
    const live = useLiveQuotes([symbol], { enabled: statsQ.isSuccess && !!statsQ.data?.data });
    const stats = statsQ.data?.data;

    const setTab = (k) => setParams((p) => { const n = new URLSearchParams(p); n.set("tab", k); return n; }, { replace: true });
    const toggleWatch = () => stats && toggle({ symbol: stats.symbol, name: stats.name });
    useHotkeys({
        // function-key style: number keys switch tabs; , and . step through the chart ranges
        ...Object.fromEntries(TABS.map(([k], i) => [String(i + 1), () => setTab(k)])),
        ",": () => setRange((r) => RANGES[(RANGES.indexOf(r) + RANGES.length - 1) % RANGES.length]),
        ".": () => setRange((r) => RANGES[(RANGES.indexOf(r) + 1) % RANGES.length]),
        "[": () => setTab(TABS[(TABS.findIndex(([k]) => k === tab) + TABS.length - 1) % TABS.length][0]),
        "]": () => setTab(TABS[(TABS.findIndex(([k]) => k === tab) + 1) % TABS.length][0]),
        w: toggleWatch
    }, { enabled: !!stats });

    if (statsQ.isPending) return <div className="space-y-4" role="status" aria-label={`Loading ${symbol}`}><Skeleton className="h-32 w-full" /><Skeleton className="h-[380px] w-full" /><Skeleton className="h-40 w-full" /></div>;
    if (statsQ.isError) {
        const nf = statsQ.error.status === 404;
        return (
            <div className="mx-auto max-w-xl py-10">
                {nf ? <EmptyState title={`No data found for “${symbol}”`} reason="That ticker doesn't exist on Yahoo Finance. Use the search box (press /) to find the right symbol, including its exchange suffix — e.g. .NS for NSE, .BO for BSE." />
                    : <ErrorState error={statsQ.error} onRetry={() => statsQ.refetch()} title={`Couldn't load ${symbol}`} />}
                <p className="mt-4 text-center"><Link to="/" className="btn">Markets overview</Link></p>
            </div>
        );
    }
    if (!stats) return <EmptyState title={`Data unavailable for ${symbol}`} reason={statsQ.data?.reason} />;

    return (
        <EvidenceMeta value={{ symbol, fetchedAt: statsQ.data?.fetchedAt, provider: statsQ.data?.provider, currency: stats?.currency }}>
        <div className="space-y-4">
            <QuoteHeader stats={stats} live={live.quotes[symbol]} watched={has(stats.symbol)} onToggleWatch={toggleWatch} onResearch={() => { setTab("research"); if (research.status === "idle" || research.status === "error") research.start(); }} researchRunning={research.status === "running"} />
            <PartialNote missing={statsQ.data.missing} />
            <PriceChart symbol={symbol} currency={stats.currency} range={range} onRangeChange={setRange} title={stats.name || symbol} />
            <KeyStats stats={stats} live={live.quotes[symbol]} />
            <div>
                <div role="tablist" aria-label="Sections" className="flex overflow-x-auto">
                    {TABS.map(([k, l], i) => <button key={k} id={`tab-${k}`} role="tab" type="button" aria-selected={tab === k} aria-controls={`panel-${k}`} onClick={() => setTab(k)} className="tab"><span className="fkey" aria-hidden="true">{i + 1}</span>{l}</button>)}
                </div>
                <div id={`panel-${tab}`} role="tabpanel" aria-labelledby={`tab-${tab}`} className="panel mt-3 p-4">
                    {tab === "overview" && <AboutPanel symbol={symbol} />}
                    {tab === "financials" && <FinancialsTable symbol={symbol} />}
                    {tab === "news" && <StockNews symbol={symbol} timezone={stats.timezone} timezoneShort={stats.timezoneShort} />}
                    {tab === "similar" && <Similar symbol={symbol} />}
                    {tab === "research" && <ResearchPanel research={research} symbol={symbol} />}
                    {tab === "ask" && <AskPanel ask={ask} symbol={symbol} />}
                    {tab === "report" && <ReportPanel symbol={symbol} />}
                </div>
            </div>
        </div>
        </EvidenceMeta>
    );
}
