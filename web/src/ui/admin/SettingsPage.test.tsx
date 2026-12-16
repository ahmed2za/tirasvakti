import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { LangProvider } from "../../i18n";
import { ADMIN_BARBERS, ADMIN_SERVICES, mockApi } from "../../test/api-mock";
import type { Reply } from "../../test/api-mock";
import { App } from "../App";

type Routes = Record<string, Reply | ((body: unknown, url: URL) => Reply)>;

const WEEK = {
  days: [0, 1, 2, 3, 4, 5].map((weekday) => ({ weekday, opens_at: "09:00:00", closes_at: "20:00:00" })),
};

function api(overrides: Routes = {}) {
  return mockApi({
    "GET /api/shop": { status: 200, body: { name: "Usta Berber", address: "x", phone: "1" } },
    "GET /api/admin/me": { status: 200, body: { email: "owner@example.com" } },
    "GET /api/admin/barbers": { status: 200, body: [...ADMIN_BARBERS].reverse() },
    "GET /api/admin/services": { status: 200, body: ADMIN_SERVICES },
    "GET /api/admin/closed-days": { status: 200, body: [{ day: "2026-12-31", note: "Yılbaşı" }] },
    "GET /api/admin/barbers/1/hours": { status: 200, body: WEEK },
    "GET /api/admin/barbers/2/hours": { status: 200, body: { days: [] } },
    "GET /api/admin/bookings": { status: 200, body: [] },
    ...overrides,
  });
}

function renderSettings(path = "/admin/settings") {
  window.history.replaceState(null, "", path);
  return render(
    <LangProvider>
      <App />
    </LangProvider>,
  );
}


beforeEach(() => {
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(new Date("2026-12-14T05:00:00Z"));
  localStorage.setItem("tv-lang", "en");
});
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe("settings", () => {
  it("is linked from the day book and back", async () => {
    api();
    const user = userEvent.setup();
    renderSettings("/admin");
    await user.click(await screen.findByRole("link", { name: "Settings" }));
    expect(await screen.findByRole("heading", { level: 1, name: "Shop settings" })).toBeInTheDocument();
    await user.click(screen.getByRole("link", { name: "Day book" }));
    expect(window.location.pathname).toBe("/admin");
  });

  it("lists barbers in order, renames one and adds one", async () => {
    const { calls } = api({
      "PATCH /api/admin/barbers/1": (body) => ({ status: 200, body: { ...ADMIN_BARBERS[0], ...(body as object) } }),
      "POST /api/admin/barbers": { status: 201, body: { id: 4, name: "Kerem", is_active: true, position: 3 } },
    });
    const user = userEvent.setup();
    renderSettings();
    const barbers = await screen.findByRole("region", { name: "Barbers" });
    const names = within(barbers).getAllByRole("textbox", { name: /^Name of / });
    expect(names.map((n) => (n as HTMLInputElement).value)).toEqual(["Ahmet", "Mehmet", "Eski"]);
    await user.clear(names[0] as HTMLElement);
    await user.type(names[0] as HTMLElement, "Ahmet Usta");
    await user.click(within(barbers).getByRole("button", { name: "Save Ahmet" }));
    await user.type(within(barbers).getByRole("textbox", { name: "New barber" }), "Kerem");
    await user.click(within(barbers).getByRole("button", { name: "Add barber" }));
    expect(await within(barbers).findByRole("textbox", { name: "Name of Kerem" })).toHaveValue("Kerem");
    expect(within(barbers).getByRole("textbox", { name: "Name of Ahmet Usta" })).toBeInTheDocument();
    expect(calls.find((c) => c.method === "PATCH")?.body).toEqual({ name: "Ahmet Usta" });
    expect(calls.find((c) => c.method === "POST")?.body).toEqual({ name: "Kerem" });
    expect(within(barbers).getByRole("checkbox", { name: "Eski takes bookings" })).not.toBeChecked();
  });

  it("moves a barber down by swapping places", async () => {
    const { calls } = api({
      "PATCH /api/admin/barbers/1": (body) => ({ status: 200, body: { ...ADMIN_BARBERS[0], ...(body as object) } }),
      "PATCH /api/admin/barbers/2": (body) => ({ status: 200, body: { ...ADMIN_BARBERS[1], ...(body as object) } }),
    });
    const user = userEvent.setup();
    renderSettings();
    const barbers = await screen.findByRole("region", { name: "Barbers" });
    expect(within(barbers).getByRole("button", { name: "Move Ahmet up" })).toBeDisabled();
    await user.click(within(barbers).getByRole("button", { name: "Move Ahmet down" }));
    await vi.waitFor(() => {
      expect(calls.filter((c) => c.method === "PATCH").map((c) => [c.url.pathname, c.body])).toEqual([
        ["/api/admin/barbers/1", { position: 1 }],
        ["/api/admin/barbers/2", { position: 0 }],
      ]);
    });
    const names = within(barbers).getAllByRole("textbox", { name: /^Name of / });
    expect(names.map((n) => (n as HTMLInputElement).value)).toEqual(["Mehmet", "Ahmet", "Eski"]);
  });

  it("lists the bookings that stop a barber from being turned off", async () => {
    api({
      "PATCH /api/admin/barbers/1": {
        status: 409,
        body: {
          error: "conflicting_bookings",
          message: "x",
          bookings: [{ id: "b1", barber_id: 1, start: "2026-12-15T07:00:00Z", end: "2026-12-15T07:30:00Z" }],
        },
      },
    });
    const user = userEvent.setup();
    renderSettings();
    const barbers = await screen.findByRole("region", { name: "Barbers" });
    await user.click(within(barbers).getByRole("checkbox", { name: "Ahmet takes bookings" }));
    const alert = await within(barbers).findByRole("alert");
    expect(alert).toHaveTextContent("Cancel or move these bookings first");
    expect(alert).toHaveTextContent("Tuesday, 15 December 2026, 10:00, Ahmet");
  });

  it("adds a service and changes a price", async () => {
    const { calls } = api({
      "POST /api/admin/services": (body) => ({
        status: 201,
        body: { id: 9, is_active: true, position: 9, ...(body as object) },
      }),
      "PATCH /api/admin/services/1": (body) => ({ status: 200, body: { ...ADMIN_SERVICES[0], ...(body as object) } }),
    });
    const user = userEvent.setup();
    renderSettings();
    const services = await screen.findByRole("region", { name: "Services" });
    const haircut = within(services).getByRole("group", { name: "Haircut" });
    const price = within(haircut).getByRole("spinbutton", { name: "Price (TL)" });
    await user.clear(price);
    await user.type(price, "300");
    await user.click(within(haircut).getByRole("button", { name: "Save Haircut" }));
    const add = within(services).getByRole("group", { name: "New service" });
    await user.click(within(add).getByRole("button", { name: "Add service" }));
    expect(within(add).getByRole("alert")).toHaveTextContent("Fill in both names and a price in whole lira.");
    await user.type(within(add).getByRole("textbox", { name: "Name (Turkish)" }), "Yıkama");
    await user.type(within(add).getByRole("textbox", { name: "Name (English)" }), "Wash");
    await user.selectOptions(within(add).getByRole("combobox", { name: "Length" }), "15");
    await user.type(within(add).getByRole("spinbutton", { name: "Price (TL)" }), "100");
    await user.click(within(add).getByRole("button", { name: "Add service" }));
    await vi.waitFor(() => {
      expect(calls.find((c) => c.method === "POST")?.body).toEqual({
        name_tr: "Yıkama",
        name_en: "Wash",
        duration_min: 15,
        price_try: 100,
      });
    });
    expect(within(services).getByRole("group", { name: "Wash" })).toBeInTheDocument();
    expect(calls.find((c) => c.method === "PATCH")?.body).toEqual({
      name_tr: "Saç kesimi",
      name_en: "Haircut",
      duration_min: 30,
      price_try: 300,
    });
  });

  it("edits a barber's weekly hours", async () => {
    const { calls } = api({ "PUT /api/admin/barbers/1/hours": { status: 200, body: WEEK } });
    const user = userEvent.setup();
    renderSettings();
    const hours = await screen.findByRole("region", { name: "Working hours" });
    const sunday = await within(hours).findByRole("checkbox", { name: "Open on Sunday" });
    expect(within(hours).getByRole("checkbox", { name: "Open on Monday" })).toBeChecked();
    expect(within(hours).getByLabelText("Monday opens")).toHaveValue("09:00");
    expect(sunday).not.toBeChecked();
    expect(within(hours).getByLabelText("Sunday opens")).toBeDisabled();
    await user.click(sunday);
    await user.click(within(hours).getByRole("checkbox", { name: "Open on Saturday" }));
    await user.click(within(hours).getByRole("button", { name: "Save hours" }));
    expect(await within(hours).findByText("Saved.")).toHaveAttribute("role", "status");
    const body = calls.find((c) => c.method === "PUT")?.body as { days: { weekday: number }[] };
    expect(body.days.map((d) => d.weekday)).toEqual([0, 1, 2, 3, 4, 6]);
    expect(body.days[0]).toEqual({ weekday: 0, opens_at: "09:00", closes_at: "20:00" });
    await user.selectOptions(within(hours).getByLabelText("Barber"), "2");
    expect(await within(hours).findByRole("checkbox", { name: "Open on Monday" })).not.toBeChecked();
  });

  it("refuses a day that closes before it opens", async () => {
    const { calls } = api();
    const user = userEvent.setup();
    renderSettings();
    const hours = await screen.findByRole("region", { name: "Working hours" });
    const closes = await within(hours).findByLabelText("Monday closes");
    await user.clear(closes);
    await user.type(closes, "08:00");
    await user.click(within(hours).getByRole("button", { name: "Save hours" }));
    expect(within(hours).getByRole("alert")).toHaveTextContent("Monday: the closing time must be later than the opening time.");
    expect(calls.some((c) => c.method === "PUT")).toBe(false);
  });

  it("adds and removes closed days", async () => {
    const { calls } = api({
      "POST /api/admin/closed-days": { status: 201, body: { day: "2027-01-01", note: null } },
      "DELETE /api/admin/closed-days/2026-12-31": { status: 204 },
    });
    const user = userEvent.setup();
    renderSettings();
    const closed = await screen.findByRole("region", { name: "Closed days" });
    expect(within(closed).getByText(/Thursday, 31 December 2026/)).toHaveTextContent("Yılbaşı");
    await user.type(within(closed).getByLabelText("Date"), "2027-01-01");
    await user.click(within(closed).getByRole("button", { name: "Close this day" }));
    await user.click(within(closed).getByRole("button", { name: "Remove Thursday, 31 December 2026" }));
    await vi.waitFor(() => {
      expect(within(closed).queryByText(/31 December/)).not.toBeInTheDocument();
    });
    expect(within(closed).getByText(/Friday, 1 January 2027/)).toBeInTheDocument();
    expect(calls.find((c) => c.method === "POST")?.body).toEqual({ day: "2027-01-01", note: null });
  });

  it("sends the owner to sign in when the session is gone", async () => {
    api({ "GET /api/admin/me": { status: 401, body: { error: "unauthorized", message: "x" } } });
    renderSettings();
    expect(await screen.findByRole("heading", { name: "Owner sign-in" })).toBeInTheDocument();
  });
});

describe("settings edges", () => {
  it("refuses empty names and dates without calling the server", async () => {
    const { calls } = api();
    const user = userEvent.setup();
    renderSettings();
    const barbers = await screen.findByRole("region", { name: "Barbers" });
    await user.click(within(barbers).getByRole("button", { name: "Add barber" }));
    expect(within(barbers).getByRole("alert")).toHaveTextContent("Enter the barber's name.");
    const closed = screen.getByRole("region", { name: "Closed days" });
    await user.click(within(closed).getByRole("button", { name: "Close this day" }));
    expect(within(closed).getByRole("alert")).toHaveTextContent("Choose a date.");
    const haircut = within(screen.getByRole("region", { name: "Services" })).getByRole("group", { name: "Haircut" });
    await user.clear(within(haircut).getByRole("textbox", { name: "Name (English)" }));
    await user.click(within(haircut).getByRole("button", { name: /^Save/ }));
    expect(calls.every((c) => c.method === "GET")).toBe(true);
  });

  it("moves a service up and stops offering one", async () => {
    const { calls } = api({
      "PATCH /api/admin/services/1": (body) => ({ status: 200, body: { ...ADMIN_SERVICES[0], ...(body as object) } }),
      "PATCH /api/admin/services/2": (body) => ({ status: 200, body: { ...ADMIN_SERVICES[1], ...(body as object) } }),
    });
    const user = userEvent.setup();
    renderSettings();
    const services = await screen.findByRole("region", { name: "Services" });
    await user.click(within(services).getByRole("button", { name: "Move Beard trim up" }));
    await user.click(await within(services).findByRole("checkbox", { name: "Haircut is offered" }));
    await vi.waitFor(() => {
      expect(within(services).getByRole("checkbox", { name: "Haircut is offered" })).not.toBeChecked();
    });
    expect(calls.filter((c) => c.method === "PATCH").map((c) => c.body)).toEqual([
      { position: 0 },
      { position: 1 },
      { is_active: false },
    ]);
    const legends = within(services).getAllByRole("group").map((g) => g.querySelector("legend")?.textContent);
    expect(legends.slice(0, 2)).toEqual(["Beard trim", "Haircut"]);
  });

  it("explains a failed change in Turkish and keeps the owner signed in", async () => {
    localStorage.setItem("tv-lang", "tr");
    api({
      "POST /api/admin/closed-days": { status: 500, body: { error: "internal_error", message: "x" } },
      "PATCH /api/admin/barbers/2": { status: 401, body: { error: "unauthorized", message: "x" } },
    });
    const user = userEvent.setup();
    renderSettings();
    const closed = await screen.findByRole("region", { name: "Kapalı günler" });
    await user.type(within(closed).getByLabelText("Tarih"), "2027-01-02");
    await user.click(within(closed).getByRole("button", { name: "Bu günü kapat" }));
    expect(await within(closed).findByRole("alert")).toHaveTextContent("Bir sorun oldu");
    const barbers = screen.getByRole("region", { name: "Berberler" });
    await user.click(within(barbers).getByRole("checkbox", { name: "Mehmet randevu alıyor" }));
    expect(await screen.findByRole("heading", { name: "Yönetim girişi" })).toBeInTheDocument();
  });

  it("offers a retry when settings cannot load", async () => {
    api({ "GET /api/admin/services": { status: 500, body: { error: "internal_error", message: "x" } } });
    renderSettings();
    expect(await screen.findByRole("button", { name: "Try again" })).toBeInTheDocument();
  });
});

it("lets a new shop set hours for its first barber without a reload", async () => {
  const { calls } = api({
    "GET /api/admin/barbers": { status: 200, body: [] },
    "POST /api/admin/barbers": { status: 201, body: { id: 1, name: "Ahmet", is_active: true, position: 0 } },
  });
  const user = userEvent.setup();
  renderSettings();
  const hours = await screen.findByRole("region", { name: "Working hours" });
  expect(within(hours).getByText("Add a barber first.")).toBeInTheDocument();
  const barbers = screen.getByRole("region", { name: "Barbers" });
  await user.type(within(barbers).getByRole("textbox", { name: "New barber" }), "Ahmet");
  await user.click(within(barbers).getByRole("button", { name: "Add barber" }));
  expect(await within(hours).findByRole("checkbox", { name: "Open on Monday" })).toBeChecked();
  expect(calls.some((c) => c.url.pathname.includes("undefined"))).toBe(false);
});

describe("settings review follow-ups", () => {
  it("shows the server's order again when a move fails halfway", async () => {
    let listed = 0;
    api({
      "GET /api/admin/barbers": () => {
        listed += 1;
        // The second list stands for whatever the server holds after the half-done move.
        return {
          status: 200,
          body: listed === 1 ? ADMIN_BARBERS : [{ ...ADMIN_BARBERS[0], position: 1 }, { ...ADMIN_BARBERS[1], position: 0 }, ADMIN_BARBERS[2]],
        };
      },
      "PATCH /api/admin/barbers/1": (body) => ({ status: 200, body: { ...ADMIN_BARBERS[0], ...(body as object) } }),
      "PATCH /api/admin/barbers/2": { status: 500, body: { error: "internal_error", message: "x" } },
    });
    const user = userEvent.setup();
    renderSettings();
    const barbers = await screen.findByRole("region", { name: "Barbers" });
    await user.click(within(barbers).getByRole("button", { name: "Move Ahmet down" }));
    expect(await within(barbers).findByRole("alert")).toHaveTextContent("Something went wrong");
    expect(listed).toBe(2);
    const names = within(barbers).getAllByRole("textbox", { name: /^Name of / });
    expect(names.map((n) => (n as HTMLInputElement).value)).toEqual(["Mehmet", "Ahmet", "Eski"]);
  });

  it("keeps a typed price when the same service is switched off", async () => {
    api({
      "PATCH /api/admin/services/1": (body) => ({ status: 200, body: { ...ADMIN_SERVICES[0], ...(body as object) } }),
    });
    const user = userEvent.setup();
    renderSettings();
    const services = await screen.findByRole("region", { name: "Services" });
    const haircut = within(services).getByRole("group", { name: "Haircut" });
    const price = within(haircut).getByRole("spinbutton", { name: "Price (TL)" });
    await user.clear(price);
    await user.type(price, "275");
    await user.click(within(haircut).getByRole("checkbox", { name: "Haircut is offered" }));
    await vi.waitFor(() => {
      expect(within(services).getByRole("checkbox", { name: "Haircut is offered" })).not.toBeChecked();
    });
    expect(within(within(services).getByRole("group", { name: "Haircut" })).getByRole("spinbutton", { name: "Price (TL)" })).toHaveValue(275);
  });
});
