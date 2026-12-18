import { useSyncExternalStore } from "react";
import { createLocalStore } from "../lib/store";

// Browser-only watchlist (localStorage). No account, no database, no sync.
const store = createLocalStore("veracity.watchlist.v1", []);

// Plain functions (no `this`) so they can be destructured safely.
function add(item) {
    const list = store.get();
    if (list.some((w) => w.symbol === item.symbol)) return;
    store.set([...list, { symbol: item.symbol, name: item.name || null, addedAt: new Date().toISOString() }].slice(-50));
}
function remove(symbol) { store.set(store.get().filter((w) => w.symbol !== symbol)); }
function toggle(item) { if (store.get().some((w) => w.symbol === item.symbol)) remove(item.symbol); else add(item); }
export const watchlistActions = { add, remove, toggle };

export default function useWatchlist() {
    const items = useSyncExternalStore(store.subscribe, store.get, store.getServer);
    return { items, has: (s) => items.some((w) => w.symbol === s), add, remove, toggle };
}
