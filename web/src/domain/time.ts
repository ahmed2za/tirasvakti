import type { Lang } from "../i18n";

// Every time on screen is shop time, whatever the device's own zone.
const SHOP_TZ = "Europe/Istanbul";
const LOCALE: Record<Lang, string> = { tr: "tr-TR", en: "en-GB" };
const HORIZON_DAYS = 14;

export function istanbulDate(instant: Date): string {
  // en-CA formats as YYYY-MM-DD.
  return new Intl.DateTimeFormat("en-CA", { timeZone: SHOP_TZ }).format(instant);
}

export function addDays(day: string, count: number): string {
  const date = new Date(`${day}T12:00:00Z`);
  date.setUTCDate(date.getUTCDate() + count);
  return date.toISOString().slice(0, 10);
}

export function next14Days(now: Date): string[] {
  const today = istanbulDate(now);
  return Array.from({ length: HORIZON_DAYS }, (_, i) => addDays(today, i));
}

export function formatTime(iso: string, lang: Lang): string {
  return new Intl.DateTimeFormat(LOCALE[lang], {
    timeZone: SHOP_TZ,
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  }).format(new Date(iso));
}

export function formatDate(iso: string, lang: Lang): string {
  return new Intl.DateTimeFormat(LOCALE[lang], {
    timeZone: SHOP_TZ,
    weekday: "long",
    day: "numeric",
    month: "long",
    year: "numeric",
  }).format(new Date(iso));
}

/** A calendar day (no time) split for the day strip; noon UTC keeps it on the same date. */
export function dayParts(day: string, lang: Lang): { weekday: string; day: string; month: string } {
  const date = new Date(`${day}T12:00:00Z`);
  const part = (options: Intl.DateTimeFormatOptions) =>
    new Intl.DateTimeFormat(LOCALE[lang], { timeZone: "UTC", ...options })
      .format(date)
      .replace(/\.$/, "");
  return {
    weekday: part({ weekday: "short" }),
    day: part({ day: "numeric" }),
    month: part({ month: "short" }),
  };
}

/** Minutes after local midnight in Istanbul. */
export function istanbulMinutes(iso: string): number {
  const parts = new Intl.DateTimeFormat("en-GB", {
    timeZone: SHOP_TZ,
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  }).formatToParts(new Date(iso));
  const value = (type: string) => Number(parts.find((p) => p.type === type)?.value);
  return value("hour") * 60 + value("minute");
}

export function clock(minutes: number): string {
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${pad(Math.floor(minutes / 60))}:${pad(minutes % 60)}`;
}

/** A shop wall-clock time as an ISO string with Istanbul's offset on that day. */
export function istanbulIso(day: string, minutes: number): string {
  const name = new Intl.DateTimeFormat("en-US", { timeZone: SHOP_TZ, timeZoneName: "longOffset" })
    .formatToParts(new Date(`${day}T12:00:00Z`))
    .find((p) => p.type === "timeZoneName")?.value;
  // "GMT+03:00"; plain "GMT" means a zero offset.
  const offset = name === undefined || name === "GMT" ? "+00:00" : name.slice(3);
  return `${day}T${clock(minutes)}:00${offset}`;
}
