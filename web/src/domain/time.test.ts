import { afterAll, beforeAll, describe, expect, it, vi } from "vitest";
import { addDays, dayParts, formatDate, formatTime, istanbulDate, next14Days } from "./time";

// A customer abroad (or a phone set to the wrong zone) must still see shop time.
beforeAll(() => {
  vi.stubEnv("TZ", "America/New_York");
});
afterAll(() => {
  vi.unstubAllEnvs();
});

describe("Istanbul time on a device in New York", () => {
  it("really runs in New York", () => {
    expect(new Date("2026-12-14T07:30:00Z").getHours()).toBe(2);
  });

  it("formats the hour in Istanbul", () => {
    expect(formatTime("2026-12-14T07:30:00Z", "tr")).toBe("10:30");
    expect(formatTime("2026-12-14T07:30:00+00:00", "en")).toBe("10:30");
  });

  it("finds the Istanbul date around midnight", () => {
    expect(istanbulDate(new Date("2026-12-14T20:59:00Z"))).toBe("2026-12-14");
    expect(istanbulDate(new Date("2026-12-14T21:00:00Z"))).toBe("2026-12-15");
  });

  it("starts the 14 days at today in Istanbul", () => {
    const days = next14Days(new Date("2026-12-14T21:30:00Z"));
    expect(days).toHaveLength(14);
    expect(days[0]).toBe("2026-12-15");
    expect(days[13]).toBe("2026-12-28");
  });

  it("names a booking's date in Istanbul", () => {
    expect(formatDate("2026-12-14T22:30:00Z", "tr")).toBe("15 Aralık 2026 Salı");
    expect(formatDate("2026-12-14T22:30:00Z", "en")).toBe("Tuesday, 15 December 2026");
  });
});

describe("calendar days", () => {
  it("adds days across month and year ends", () => {
    expect(addDays("2026-12-31", 1)).toBe("2027-01-01");
    expect(addDays("2027-03-01", -1)).toBe("2027-02-28");
  });

  it("names the parts of a day for the strip", () => {
    expect(dayParts("2026-12-14", "tr")).toEqual({ weekday: "Pzt", day: "14", month: "Ara" });
    expect(dayParts("2026-12-14", "en")).toEqual({ weekday: "Mon", day: "14", month: "Dec" });
  });
});
