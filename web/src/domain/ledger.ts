import { istanbulMinutes } from "./time";

export const STEP_MIN = 15;
const DAY_FROM = 8 * 60;
const DAY_TO = 21 * 60;

interface Span {
  start: string;
  end: string;
}

/** The hours the ledger shows: the usual day, widened to whole hours around anything outside it. */
export function ledgerWindow(spans: Span[]): { from: number; to: number } {
  let from = DAY_FROM;
  let to = DAY_TO;
  for (const span of spans) {
    from = Math.min(from, Math.floor(istanbulMinutes(span.start) / 60) * 60);
    // An end at local midnight reads as 0; treat it as the end of the day.
    const end = istanbulMinutes(span.end) || 24 * 60;
    to = Math.max(to, Math.ceil(end / 60) * 60);
  }
  return { from, to };
}

/** CSS grid lines (1-based) for a span, one row per 15 minutes from `from`. */
export function ledgerRows(span: Span, from: number): { start: number; end: number } {
  const start = Math.floor((istanbulMinutes(span.start) - from) / STEP_MIN) + 1;
  const end = Math.ceil(((istanbulMinutes(span.end) || 24 * 60) - from) / STEP_MIN) + 1;
  return { start, end: Math.max(end, start + 1) };
}
