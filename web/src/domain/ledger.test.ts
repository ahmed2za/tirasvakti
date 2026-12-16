import { describe, expect, it } from "vitest";
import { clock, istanbulIso, istanbulMinutes } from "./time";
import { ledgerRows, ledgerWindow } from "./ledger";

describe("Istanbul minutes", () => {
  it("reads and writes shop time", () => {
    expect(istanbulMinutes("2026-12-14T07:15:00Z")).toBe(10 * 60 + 15);
    expect(istanbulIso("2026-12-14", 10 * 60 + 15)).toBe("2026-12-14T10:15:00+03:00");
    expect(clock(9 * 60 + 5)).toBe("09:05");
  });
});

describe("ledgerWindow", () => {
  it("is 08:00 to 21:00 on a normal day", () => {
    expect(ledgerWindow([])).toEqual({ from: 8 * 60, to: 21 * 60 });
  });

  it("stretches to whole hours around bookings outside it", () => {
    const early = { start: "2026-12-14T03:30:00Z", end: "2026-12-14T04:00:00Z" }; // 06:30-07:00
    const late = { start: "2026-12-14T18:30:00Z", end: "2026-12-14T19:15:00Z" }; // 21:30-22:15
    expect(ledgerWindow([early, late])).toEqual({ from: 6 * 60, to: 23 * 60 });
  });
});

describe("ledgerRows", () => {
  it("turns a booking into grid rows of 15 minutes", () => {
    const booking = { start: "2026-12-14T07:00:00Z", end: "2026-12-14T07:30:00Z" }; // 10:00-10:30
    expect(ledgerRows(booking, 8 * 60)).toEqual({ start: 9, end: 11 });
  });

  it("gives a booking at least one row", () => {
    const booking = { start: "2026-12-14T07:00:00Z", end: "2026-12-14T07:05:00Z" };
    expect(ledgerRows(booking, 8 * 60)).toEqual({ start: 9, end: 10 });
  });
});
