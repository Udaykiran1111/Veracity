// v1 spec excludes auth and server-side watchlist. Both stay OFF by default.
const on = (v) => ["1", "true", "yes", "on"].includes(String(v ?? "").toLowerCase());

export const FEATURES = {
    auth: on(import.meta.env.VITE_FEATURE_AUTH),
    watchlistApi: on(import.meta.env.VITE_FEATURE_WATCHLIST_API)
};
