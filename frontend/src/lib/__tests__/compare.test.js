import { describe, expect, it } from "vitest";
import { mergeSeries, parseSymbols, toPercent } from "../compare";

const P = (t, c) => ({ t: new Date(t).toISOString(), c });
describe("compare series", () => {
    it("rebases each series to 0% at its first close", () => {
        const s = toPercent([P(1000, 200), P(2000, 220), P(3000, 190)]);
        expect(s.map((x) => Number(x.pct.toFixed(2)))).toEqual([0, 10, -5]);
    });
    it("ignores bad points and empty input", () => {
        expect(toPercent([])).toEqual([]);
        expect(toPercent([{ t: "x", c: null }])).toEqual([]);
        expect(toPercent([P(1000, 0)])).toEqual([]);
    });
    it("merges on the union of timestamps with forward fill; null before a series starts", () => {
        const a = toPercent([P(1000, 100), P(3000, 110)]);
        const b = toPercent([P(2000, 50), P(3000, 55)]);
        const rows = mergeSeries({ A: a, B: b });
        expect(rows.map((r) => r.t)).toEqual([1000, 2000, 3000]);
        expect(rows[0]).toMatchObject({ A: 0, B: null });
        expect(rows[1]).toMatchObject({ A: 0, B: 0 });          // A forward-filled
        expect(rows[2].A).toBeCloseTo(10); expect(rows[2].B).toBeCloseTo(10);
    });
    it("parses, validates and caps the symbol list at 3", () => {
        expect(parseSymbols("aapl, msft ,TMPV.NS,RELIANCE.NS")).toEqual(["AAPL", "MSFT", "TMPV.NS"]);
        expect(parseSymbols("AAPL,AAPL,<script>")).toEqual(["AAPL"]);
        expect(parseSymbols("")).toEqual([]);
    });
});
