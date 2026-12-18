import { useState } from "react";
import IndicesStrip from "../components/market/IndicesStrip";
import useIndices from "../hooks/useIndices";
import PriceChart from "../components/chart/PriceChart";
import MoversTable from "../components/market/MoversTable";
import MarketNewsList from "../components/market/MarketNewsList";
import MarketStatus from "../components/market/MarketStatus";
import WatchlistPanel from "../components/market/WatchlistPanel";

export default function Home() {
    const indices = useIndices();
    const [picked, setPicked] = useState(null);
    const [region, setRegion] = useState("us");   // one US/India switch drives both movers and news
    const selected = picked || indices.list[0]?.symbol || "^GSPC";
    const sel = indices.list.find((i) => i.symbol === selected);
    return (
        <div className="space-y-4">
            <h1 className="sr-only">Markets overview</h1>
            <IndicesStrip indices={indices} selected={selected} onSelect={setPicked} />
            <div className="grid grid-cols-1 gap-4 lg:grid-cols-[minmax(0,1fr)_22rem]">
                <div className="min-w-0 space-y-4">
                    <div>
                        <h2 className="mb-1.5">{sel?.name || selected} <span className="num text-meta font-normal text-muted">{selected}</span></h2>
                        <PriceChart symbol={selected} currency={sel?.currency} title={sel?.name || selected} />
                    </div>
                    <MoversTable region={region} onRegionChange={setRegion} />
                </div>
                <aside className="min-w-0 space-y-4" aria-label="Sidebar">
                    <WatchlistPanel />
                    <MarketStatus indices={indices.list} />
                    <MarketNewsList region={region} />
                </aside>
            </div>
        </div>
    );
}
