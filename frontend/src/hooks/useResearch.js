import { useCallback, useEffect, useRef, useState } from "react";
import { API_BASE } from "../lib/api";

export const STAGES = ["validated", "profile", "prices", "financials", "news", "peers", "evidence", "scorecard", "narrative", "done"];
const WAKE_AFTER_MS = 6000;     // no first byte yet: the free-tier server is probably cold-starting
const MAX_RECONNECTS = 3;

const initial = { status: "idle", stages: {}, result: null, error: null, waking: false, reconnecting: 0 };

// Live research run over SSE. State survives tab switches because the hook lives in the stock page.
// Connection drops before the result trigger a limited reconnect with backoff (a run restarts from scratch: the server is stateless).
export default function useResearch(symbol) {
    const [state, setState] = useState(initial);
    const es = useRef(null), timers = useRef([]), attempt = useRef(0);

    const clear = useCallback(() => { timers.current.forEach(clearTimeout); timers.current = []; if (es.current) { es.current.close(); es.current = null; } }, []);
    // the stock page mounts this hook with key={symbol}, so state resets per symbol; just clean up on unmount
    useEffect(() => clear, [clear]);
    const connectRef = useRef(() => {});

    const connect = useCallback(() => {
        clear();
        const src = new EventSource(`${API_BASE}/api/research/stream/${encodeURIComponent(symbol)}`);
        es.current = src;
        let gotAny = false;
        timers.current.push(setTimeout(() => { if (!gotAny) setState((s) => (s.status === "running" ? { ...s, waking: true } : s)); }, WAKE_AFTER_MS));
        const touch = () => { gotAny = true; };
        src.addEventListener("hello", () => { touch(); setState((s) => ({ ...s, waking: false, reconnecting: 0 })); });
        src.addEventListener("stage", (ev) => { touch(); const d = JSON.parse(ev.data); setState((s) => ({ ...s, waking: false, stages: { ...s.stages, [d.stage]: d } })); });
        src.addEventListener("result", (ev) => { touch(); const result = JSON.parse(ev.data); clear(); setState((s) => ({ ...s, status: "done", result, waking: false, reconnecting: 0 })); });
        src.addEventListener("error", (ev) => {
            if (ev.data) {   // server-sent application error: do not retry
                const d = JSON.parse(ev.data); clear();
                setState((s) => ({ ...s, status: "error", error: d, waking: false }));
                return;
            }
            // transport error: back off and reconnect a few times
            clear();
            if (attempt.current >= MAX_RECONNECTS) { setState((s) => ({ ...s, status: "error", waking: false, error: { code: "CONNECTION", message: "Could not reach the server. Check your connection and retry." } })); return; }
            const delay = 1500 * 2 ** attempt.current; attempt.current += 1;
            setState((s) => ({ ...s, stages: {}, reconnecting: attempt.current }));
            timers.current.push(setTimeout(() => connectRef.current(), delay));
        });
    }, [symbol, clear]);
    useEffect(() => { connectRef.current = connect; }, [connect]);

    const start = useCallback(() => { attempt.current = 0; setState({ ...initial, status: "running" }); connect(); }, [connect]);
    const cancel = useCallback(() => { clear(); setState((s) => ({ ...s, status: s.result ? "done" : "idle", waking: false })); }, [clear]);
    return { ...state, start, cancel };
}
