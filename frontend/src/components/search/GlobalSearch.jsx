import { useEffect, useId, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { Search } from "lucide-react";
import { getJson } from "../../lib/api";
import { fmtSignedPct, dirClass, fmtPrice } from "../../lib/format";
import CompanyLogo from "../common/CompanyLogo";
import { ErrorState } from "../common/States";

function useDebounced(value, ms) {
    const [v, setV] = useState(value);
    useEffect(() => { const t = setTimeout(() => setV(value), ms); return () => clearTimeout(t); }, [value, ms]);
    return v;
}

// "/" focuses (handled by the shell via the exposed ref). Equities + ETFs, exchange and currency shown.
export default function GlobalSearch({ inputRef }) {
    const navigate = useNavigate();
    const [text, setText] = useState("");
    const [open, setOpen] = useState(false);
    const [active, setActive] = useState(0);
    const rootRef = useRef(null);
    const listId = useId();
    const q = useDebounced(text.trim(), 250);

    const search = useQuery({
        queryKey: ["search", q],
        queryFn: () => getJson("/api/company/search", { q }),
        enabled: q.length >= 1,
        staleTime: 5 * 60_000,
        retry: 1
    });
    const results = search.data?.results || [];
    const hints = search.data?.hints || [];

    useEffect(() => {
        const onDoc = (e) => { if (rootRef.current && !rootRef.current.contains(e.target)) setOpen(false); };
        document.addEventListener("mousedown", onDoc);
        return () => document.removeEventListener("mousedown", onDoc);
    }, []);

    const go = (r) => { setOpen(false); setText(""); inputRef?.current?.blur(); navigate(`/stock/${encodeURIComponent(r.symbol)}`); };
    const onKey = (e) => {
        if (e.key === "ArrowDown") { e.preventDefault(); setOpen(true); setActive((a) => Math.min(a + 1, Math.max(results.length - 1, 0))); }
        else if (e.key === "ArrowUp") { e.preventDefault(); setActive((a) => Math.max(a - 1, 0)); }
        else if (e.key === "Enter") {
            if (results[active]) go(results[active]);
            else if (/^[A-Za-z0-9^][A-Za-z0-9.\-=^]{0,14}$/.test(text.trim())) go({ symbol: text.trim().toUpperCase() });
        } else if (e.key === "Escape") { setOpen(false); e.target.blur(); }
    };
    const showPanel = open && q.length >= 1;

    return (
        <div ref={rootRef} className="relative w-full max-w-xl" role="search">
            <label htmlFor={`${listId}-input`} className="sr-only">Search companies, tickers and ETFs</label>
            <div className="relative">
                <Search size={15} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-muted" aria-hidden="true" />
                <input ref={inputRef} id={`${listId}-input`} type="text" role="combobox" aria-expanded={showPanel} aria-controls={listId} aria-autocomplete="list"
                    aria-activedescendant={showPanel && results[active] ? `${listId}-${active}` : undefined}
                    value={text} onChange={(e) => { setText(e.target.value); setOpen(true); setActive(0); }} onFocus={() => setOpen(true)} onKeyDown={onKey}
                    placeholder="Search stocks, ETFs…  ( / )" autoComplete="off" spellCheck={false}
                    className="w-full rounded-md bg-surface py-2 pl-9 pr-3 text-table text-ink placeholder:text-muted" />
            </div>
            {showPanel && (
                <div className="absolute left-0 right-0 top-full z-40 mt-1 max-h-[70vh] overflow-auto rounded-lg bg-surface shadow-xl">
                    {hints.map((h) => <p key={h} role="note" className="bg-surface2 px-3 py-2 text-meta text-accent">{h}</p>)}
                    {search.isFetching && results.length === 0 && <p className="px-3 py-3 text-meta text-muted" role="status">Searching…</p>}
                    {search.isError && <ErrorState error={search.error} onRetry={() => search.refetch()} title="Search failed" className="m-2" />}
                    {!search.isFetching && !search.isError && search.data && results.length === 0 && <p className="px-3 py-3 text-meta text-muted" role="status">No stocks or ETFs match “{q}”.</p>}
                    <ul id={listId} role="listbox" aria-label="Search results">
                        {results.map((r, i) => (
                            <li key={r.symbol} id={`${listId}-${i}`} role="option" aria-selected={i === active} onMouseEnter={() => setActive(i)} onMouseDown={(e) => { e.preventDefault(); go(r); }}
                                className={`flex cursor-pointer items-center gap-3 px-3 py-2 ${i === active ? "bg-surface2" : ""}`}>
                                <CompanyLogo symbol={r.symbol} name={r.name} className="h-8 w-8 shrink-0 rounded text-meta" />
                                <div className="min-w-0 flex-1">
                                    <p className="truncate text-table font-medium"><span className="num">{r.symbol}</span> <span className="font-normal text-muted">{r.name}</span></p>
                                    <p className="truncate text-caption text-muted">
                                        {r.quoteType === "ETF" ? "ETF · " : ""}{r.exchange || "—"} · {r.currency || "—"}
                                        {r.alsoListedOn?.length ? ` · also on ${r.alsoListedOn.map((a) => a.symbol).join(", ")}` : ""}
                                    </p>
                                </div>
                                <div className="num text-right text-meta">
                                    <p>{fmtPrice(r.price, r.currency)}</p>
                                    <p className={dirClass(r.changePercent)}>{fmtSignedPct(r.changePercent)}</p>
                                </div>
                            </li>
                        ))}
                    </ul>
                </div>
            )}
        </div>
    );
}
