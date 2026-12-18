import { useQuery } from "@tanstack/react-query";
import { getJson } from "../../lib/api";

export const RANGES = ["1D", "5D", "1M", "6M", "YTD", "1Y", "5Y", "MAX"];
export const RANGE_KEYS = { 1: "1D", 2: "5D", 3: "1M", 4: "6M", 5: "YTD", 6: "1Y", 7: "5Y", 0: "MAX" };

export function useChart(symbol, range) {
    return useQuery({
        queryKey: ["chart", symbol, range],
        queryFn: async () => (await getJson(`/api/stocks/${encodeURIComponent(symbol)}/chart`, { range })).data,
        enabled: !!symbol,
        staleTime: range === "1D" || range === "5D" ? 30_000 : 5 * 60_000,
        refetchInterval: range === "1D" ? 60_000 : false,
        retry: (n, e) => n < 1 && e?.status !== 404 && e?.status !== 400
    });
}
