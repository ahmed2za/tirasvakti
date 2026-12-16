import { describe, expect, it } from "vitest";
import { toIcs } from "./ics";

const event = {
  id: "0b8f2c3e-9a1d-4c5e-8f00-1234567890ab",
  start: "2026-12-14T08:00:00+00:00",
  end: "2026-12-14T08:30:00Z",
  title: "Saç kesimi; Ahmet",
  location: "Cumhuriyet Cad. No: 12, Erzincan",
  description: "Berber: Ahmet\nTel: 0446 000 00 00",
  stamp: new Date("2026-12-13T10:00:00Z"),
};

describe("toIcs", () => {
  const text = toIcs(event);
  const lines = text.split("\r\n");

  it("uses CRLF and wraps one event", () => {
    expect(text.endsWith("\r\n")).toBe(true);
    expect(lines[0]).toBe("BEGIN:VCALENDAR");
    expect(lines).toContain("BEGIN:VEVENT");
    expect(lines.at(-2)).toBe("END:VCALENDAR");
    expect(text.replace(/\r\n/g, "")).not.toMatch(/\n/);
  });

  it("writes UTC times and a stable UID", () => {
    expect(lines).toContain("DTSTART:20261214T080000Z");
    expect(lines).toContain("DTEND:20261214T083000Z");
    expect(lines).toContain("DTSTAMP:20261213T100000Z");
    expect(lines).toContain(`UID:${event.id}@tirasvakti`);
  });

  it("escapes text", () => {
    expect(lines).toContain("SUMMARY:Saç kesimi\\; Ahmet");
    expect(lines).toContain("LOCATION:Cumhuriyet Cad. No: 12\\, Erzincan");
    expect(lines).toContain("DESCRIPTION:Berber: Ahmet\\nTel: 0446 000 00 00");
  });

  it("escapes a backslash before anything else", () => {
    expect(toIcs({ ...event, title: "a\\b" }).split("\r\n")).toContain("SUMMARY:a\\\\b");
  });

  it("folds lines at 75 octets without splitting a letter", () => {
    const long = toIcs({ ...event, location: "Ğ".repeat(80) });
    const folded = long.split("\r\n");
    const encoder = new TextEncoder();
    for (const line of folded) expect(encoder.encode(line).length).toBeLessThanOrEqual(75);
    const unfolded = long.replace(/\r\n /g, "");
    expect(unfolded).toContain(`LOCATION:${"Ğ".repeat(80)}`);
  });
});
