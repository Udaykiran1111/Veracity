import { describe, expect, it } from "vitest";
import { formatMetric } from "../formatMetric";

describe("formatMetric: big money is compact", () => {
    it("US market cap -> $4.92T, never a raw 13-digit number", () => {
        expect(formatMetric({ value: 4921323159552, unit: "currency", currency: "USD" })).toBe("$4.92T");
    });
    it("INR uses Cr / L Cr", () => {
        expect(formatMetric({ value: 1.9e13, unit: "currency", currency: "INR" })).toMatch(/L Cr$/);
        expect(formatMetric({ value: 5e10, unit: "currency", currency: "INR" })).toMatch(/Cr$/);
    });
    it("small amounts keep full precision; null is a dash", () => {
        expect(formatMetric({ value: 123.456, unit: "currency", currency: "USD" })).toBe("$123.46");
        expect(formatMetric({ value: null, unit: "currency" })).toBe("—");
    });
});
