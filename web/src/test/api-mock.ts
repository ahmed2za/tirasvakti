import { vi } from "vitest";

export interface Reply {
  status: number;
  body?: unknown;
}
type Route = Reply | ((body: unknown, url: URL) => Reply);

/** Replaces fetch; routes are keyed "METHOD /path" and see the parsed JSON body. */
export function mockApi(routes: Record<string, Route>) {
  const calls: { method: string; url: URL; body: unknown }[] = [];
  const fetchMock = vi.fn((input: string, init?: RequestInit) => {
    const url = new URL(input, "http://127.0.0.1");
    const method = init?.method ?? "GET";
    const body: unknown = typeof init?.body === "string" ? JSON.parse(init.body) : undefined;
    calls.push({ method, url, body });
    const route = routes[`${method} ${url.pathname}`];
    const reply =
      route === undefined
        ? { status: 404, body: { error: "not_found", message: "no route" } }
        : typeof route === "function"
          ? route(body, url)
          : route;
    return Promise.resolve(
      new Response(reply.body === undefined ? null : JSON.stringify(reply.body), {
        status: reply.status,
      }),
    );
  });
  vi.stubGlobal("fetch", fetchMock);
  return { calls, fetchMock };
}

export const SHOP = { name: "Usta Berber", address: "Cumhuriyet Cad. 12, Erzincan", phone: "0446 000 00 00", demo: false };
export const SERVICES = [
  { id: 1, name_tr: "Saç kesimi", name_en: "Haircut", duration_min: 30, price_try: 250 },
  { id: 2, name_tr: "Sakal", name_en: "Beard trim", duration_min: 15, price_try: 150 },
];
export const BARBERS = [
  { id: 1, name: "Ahmet" },
  { id: 2, name: "Mehmet" },
];
export const BOOKING_ID = "0b8f2c3e-9a1d-4c5e-8f00-1234567890ab";

export const ADMIN_BARBERS = [
  { id: 1, name: "Ahmet", is_active: true, position: 0 },
  { id: 2, name: "Mehmet", is_active: true, position: 1 },
  { id: 3, name: "Eski", is_active: false, position: 2 },
];
export const ADMIN_SERVICES = SERVICES.map((s, i) => ({ ...s, is_active: true, position: i }));

export function adminBooking(over: Record<string, unknown>) {
  return {
    id: "b1",
    barber_id: 1,
    service_id: 1,
    kind: "customer",
    status: "active",
    source: "web",
    start: "2026-12-14T07:00:00Z",
    end: "2026-12-14T07:30:00Z",
    customer_name: "Ali Kaya",
    customer_phone: "+905551112233",
    note: null,
    ...over,
  };
}
