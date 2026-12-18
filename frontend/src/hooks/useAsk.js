import { useCallback, useRef, useState } from "react";
import { postJson } from "../lib/api";

// Session chat history, kept in memory (lost on reload by design). The stock page mounts it with key={symbol}.
export default function useAsk(symbol) {
    const [messages, setMessages] = useState([]);
    const seq = useRef(0);
    const run = useCallback(async (id, question) => {
        setMessages((m) => m.map((x) => (x.id === id ? { ...x, state: "pending", res: null, error: null } : x)));
        try {
            const res = await postJson(`/api/stocks/${encodeURIComponent(symbol)}/ask`, { question });
            setMessages((m) => m.map((x) => (x.id === id ? { ...x, state: "done", res } : x)));
        } catch (e) {
            setMessages((m) => m.map((x) => (x.id === id ? { ...x, state: "error", error: e.status === 0 ? "Could not reach the server." : e.message } : x)));
        }
    }, [symbol]);
    const ask = useCallback((question) => {
        const q = question.trim(); if (!q) return;
        const id = ++seq.current;
        setMessages((m) => [...m, { id, question: q, state: "pending", res: null }]);
        run(id, q);
    }, [run]);
    const retry = useCallback((id) => { const m = messages.find((x) => x.id === id); if (m) run(id, m.question); }, [messages, run]);
    const clear = useCallback(() => setMessages([]), []);
    return { messages, ask, retry, clear };
}
