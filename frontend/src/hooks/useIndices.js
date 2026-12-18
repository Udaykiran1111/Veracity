import { useQueries } from "@tanstack/react-query";
import { getJson } from "../lib/api";

const REGIONS = ["us", "india", "global"];

export default function useIndices() {
    const qs = useQueries({ queries: REGIONS.map((r) => ({ queryKey: ["indices", r], queryFn: () => getJson("/api/market/indices", { region: r }), refetchInterval: 60_000, staleTime: 30_000 })) });
    const list = qs.flatMap((q) => q.data?.indices || []);
    return { qs, list, pending: qs.every((q) => q.isPending), allFailed: qs.every((q) => q.isError), unavailable: qs.flatMap((q) => q.data?.unavailable || []) };
}
