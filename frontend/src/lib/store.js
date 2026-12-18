// Minimal localStorage-backed external store for useSyncExternalStore (no auth, no DB).
export function createLocalStore(key, fallback) {
    const listeners = new Set();
    let cache = null; // parsed snapshot (stable reference between changes)
    const read = () => {
        try { const raw = localStorage.getItem(key); return raw === null ? fallback : JSON.parse(raw); } catch { return fallback; }
    };
    const emit = () => { cache = null; listeners.forEach((l) => l()); };
    if (typeof window !== "undefined") window.addEventListener("storage", (e) => { if (e.key === key) emit(); });
    return {
        get: () => (cache ??= read()),
        set(value) { try { localStorage.setItem(key, JSON.stringify(value)); } catch { /* private mode: keep in memory */ } cache = value; listeners.forEach((l) => l()); },
        subscribe(l) { listeners.add(l); return () => listeners.delete(l); },
        getServer: () => fallback
    };
}
