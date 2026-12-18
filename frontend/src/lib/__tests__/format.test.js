import { describe, expect, it } from "vitest";
import { fmtCompact, fmtPrice, fmtTime, fmtDateTime, fmtVolume, fmtNum, tzAbbr } from "../format";
import { peState } from "../peState";

describe("negative money: sign before the symbol", () => {
    it("formats -₹6.68 and -$1.20, never ₹-6.68", () => {
        expect(fmtPrice(-6.68, "INR")).toBe("−₹6.68");
        expect(fmtPrice(-1.2, "USD")).toBe("−$1.20");
        expect(fmtPrice(1.2, "USD")).toBe("$1.20");
        expect(fmtPrice(-6.68, "INR")).not.toMatch(/₹[−-]/);
    });
    it("null stays a dash", () => expect(fmtPrice(null, "USD")).toBe("—"));
});

describe("Indian number formatting", () => {
    it("groups the Indian way", () => {
        expect(fmtPrice(132000.5, "INR")).toBe("₹1,32,000.50");
        expect(fmtNum(1284.7, 2, "INR")).toBe("1,284.70");
    });
    it("compact: one consistent Cr / L Cr scheme, no ₹17330.00 Cr", () => {
        expect(fmtCompact(98208e7, "INR")).toBe("₹98,208 Cr");
        expect(fmtCompact(17330e7, "INR")).toBe("₹17,330 Cr");
        expect(fmtCompact(3.72e12, "INR")).toBe("₹3.72 L Cr");
        expect(fmtCompact(456.3e7, "INR")).toBe("₹456.30 Cr");
        expect(fmtCompact(12.5e5, "INR")).toBe("₹12.50 L");
        expect(fmtCompact(-17330e7, "INR")).toBe("−₹17,330 Cr");
        for (const v of [5e9, 17330e7, 98208e7, 3.72e12]) expect(fmtCompact(v, "INR")).not.toMatch(/\d{5,}/);
    });
    it("non-INR uses T/B/M", () => {
        expect(fmtCompact(3.1e12, "USD")).toBe("$3.10T");
        expect(fmtCompact(2.5e9, "USD")).toBe("$2.50B");
    });
    it("Indian share counts use L / Cr", () => {
        expect(fmtVolume(12_345_678, "INR")).toBe("1.23 Cr");
        expect(fmtVolume(250_000, "INR")).toBe("2.50 L");
        expect(fmtVolume(12_345_678, "USD")).toBe("12.35M");
    });
});

describe("exchange time zones", () => {
    const t = "2026-12-11T18:49:00Z";
    it("US shows ET", () => expect(fmtTime(t, "America/New_York", "EST")).toBe("1:49 PM ET"));
    it("India shows IST", () => expect(fmtTime("2026-12-11T10:09:06Z", "Asia/Kolkata", "IST")).toBe("3:39 PM IST"));
    it("derives an abbreviation without a provider one", () => {
        expect(tzAbbr("Asia/Kolkata")).toBe("IST");
        expect(tzAbbr("America/New_York", new Date(t))).toBe("ET");
    });
    it("is independent of the browser zone (same string for the same instant)", () => {
        expect(fmtDateTime(t, "America/New_York")).toBe("Dec 11, 1:49 PM ET");
    });
    it("says so when the zone is unknown instead of guessing", () => expect(fmtTime(t)).toMatch(/\(your time\)$/));
    it("bad input is a dash", () => expect(fmtTime("nope", "Asia/Kolkata")).toBe("—"));
});

describe("P/E with non-positive earnings is N/M, not unavailable", () => {
    const pe = { value: null, unit: "ratio" };
    it("negative EPS", () => {
        const s = peState(pe, { value: -6.68 }, "INR");
        expect(s.display).toBe("N/M (negative earnings)");
        expect(s.metric.note).toContain("−₹6.68");
    });
    it("zero EPS", () => expect(peState(pe, { value: 0 }, "USD").display).toBe("N/M (zero earnings)"));
    it("missing EPS stays unavailable (no N/M claim)", () => expect(peState(pe, { value: null }, "USD")).toBeNull());
    it("a real P/E is left alone", () => expect(peState({ value: 31 }, { value: 6 }, "USD")).toBeNull());
});
