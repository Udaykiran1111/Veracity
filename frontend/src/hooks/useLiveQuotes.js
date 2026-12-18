import { useEffect, useState } from "react";
import { API_BASE, getJson } from "../lib/api";

// Live quotes via SSE (GET /api/quotes/stream). The backend polls Yahoo once per symbol for all clients.
// If the stream keeps failing, falls back to polling GET /api/quotes every 15 s. Returns the latest view per symbol.
export default function useLiveQuotes(symbols, { enabled = true } = {}) {
    const key = [...new Set((symbols || []).filter(Boolean).map((s) => s.toUpperCase()))].sort().slice(0, 25).join(",");
    const [state, setState] = useState({ quotes: {}, status: "connecting" });

    useEffect(() => {
        if (!key || !enabled) return undefined;
        let es = null, timer = null, errors = 0, closed = false;

        const apply = (q) => setState((s) => ({ ...s, quotes: { ...s.quotes, [q.symbol]: q } }));
        const poll = async () => {
            try {
                const r = await getJson("/api/quotes", { symbols: key });
                (r.quotes || []).forEach(apply);
                (r.unavailable || []).forEach((sym) => apply({ symbol: sym, unavailable: true }));
                setState((s) => ({ ...s, status: "polling" }));
            } catch { setState((s) => ({ ...s, status: "offline" })); }
        };
        const startPolling = () => { if (timer || closed) return; poll(); timer = setInterval(poll, 15000); };

        if (typeof EventSource === "undefined") startPolling();
        else {
            es = new EventSource(`${API_BASE}/api/quotes/stream?symbols=${encodeURIComponent(key)}`);
            es.addEventListener("hello", () => { errors = 0; setState((s) => ({ ...s, status: "live" })); });
            es.addEventListener("quote", (e) => { try { apply(JSON.parse(e.data)); } catch { /* ignore malformed event */ } });
            es.addEventListener("unavailable", (e) => { try { apply(JSON.parse(e.data)); } catch { /* ignore */ } });
            es.onerror = () => {
                errors++;
                setState((s) => ({ ...s, status: "reconnecting" }));
                if (errors >= 3) { es.close(); startPolling(); }
            };
        }
        return () => { closed = true; if (es) es.close(); if (timer) clearInterval(timer); };
    }, [key, enabled]);

    return state;
}
