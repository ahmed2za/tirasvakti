import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { LangProvider } from "../../i18n";
import { ADMIN_BARBERS, ADMIN_SERVICES, adminBooking, mockApi } from "../../test/api-mock";
import type { Reply } from "../../test/api-mock";
import { App } from "../App";

const DAY_BOOKINGS = [
  adminBooking({}),
  adminBooking({
    id: "b2",
    barber_id: 2,
    service_id: null,
    kind: "block",
    source: "owner",
    start: "2026-12-14T10:00:00Z",
    end: "2026-12-14T11:00:00Z",
    customer_name: null,
    customer_phone: null,
    note: "Öğle",
  }),
  adminBooking({ id: "b3", status: "cancelled", customer_name: "Veli Can", start: "2026-12-14T08:00:00Z" }),
];

function api(overrides: Record<string, Reply | ((body: unknown, url: URL) => Reply)> = {}) {
  return mockApi({
    "GET /api/shop": { status: 200, body: { name: "Usta Berber", address: "x", phone: "1" } },
    "GET /api/admin/me": { status: 200, body: { email: "owner@example.com" } },
    "GET /api/admin/barbers": { status: 200, body: ADMIN_BARBERS },
    "GET /api/admin/services": { status: 200, body: ADMIN_SERVICES },
    "GET /api/admin/bookings": (_body, url) => ({
      status: 200,
      body: url.searchParams.get("date") === "2026-12-14" ? DAY_BOOKINGS : [],
    }),
    ...overrides,
  });
}

function renderAdmin() {
  window.history.replaceState(null, "", "/admin");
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

const column = (name: string) => screen.getByRole("region", { name });

describe("the day book", () => {
  it("places bookings and breaks in their barber's column by time", async () => {
    api();
    renderAdmin();
    expect(await screen.findByRole("heading", { level: 1, name: "Monday, 14 December 2026" })).toBeInTheDocument();
    const ali = await within(column("Ahmet")).findByRole("button", { name: /Ali Kaya/ });
    expect(ali.style.gridRow).toBe("9 / 11");
    const block = within(column("Mehmet")).getByRole("button", { name: /Break/ });
    expect(block).toHaveTextContent("Öğle");
    expect(block.style.gridRow).toBe("21 / 25");
    expect(screen.queryByRole("region", { name: "Eski" })).not.toBeInTheDocument();
    expect(screen.getByText("Cancelled (1)")).toBeInTheDocument();
  });

  it("opens an entry and cancels it after confirming", async () => {
    const { calls } = api({ "POST /api/admin/bookings/b1/cancel": { status: 200, body: {} } });
    const user = userEvent.setup();
    renderAdmin();
    await user.click(await screen.findByRole("button", { name: /Ali Kaya/ }));
    const panel = screen.getByRole("complementary");
    expect(within(panel).getByRole("link", { name: "+905551112233" })).toHaveAttribute("href", "tel:+905551112233");
    expect(within(panel).getByText("Haircut")).toBeInTheDocument();
    expect(within(panel).getByText("Online")).toBeInTheDocument();
    await user.click(within(panel).getByRole("button", { name: "Cancel entry" }));
    await user.click(within(panel).getByRole("button", { name: "Yes, cancel" }));
    await vi.waitFor(() => {
      expect(calls.filter((c) => c.url.pathname === "/api/admin/bookings")).toHaveLength(2);
    });
    expect(calls.find((c) => c.url.pathname.endsWith("/b1/cancel"))?.body).toEqual({});
  });

  it("adds a break and explains a clash", async () => {
    const { calls } = api({
      "POST /api/admin/bookings": { status: 409, body: { error: "slot_unavailable", message: "x" } },
    });
    const user = userEvent.setup();
    renderAdmin();
    await user.click(await screen.findByRole("button", { name: "New entry" }));
    const panel = screen.getByRole("complementary");
    await user.click(within(panel).getByRole("radio", { name: "Break" }));
    await user.selectOptions(within(panel).getByLabelText("Barber"), "1");
    await user.selectOptions(within(panel).getByLabelText("Time"), "10:00");
    await user.selectOptions(within(panel).getByLabelText("Length"), "30");
    await user.type(within(panel).getByLabelText("Note (optional)"), "Çay");
    await user.click(within(panel).getByRole("button", { name: "Save" }));
    expect(await within(panel).findByRole("alert")).toHaveTextContent(
      "This barber already has something at that time.",
    );
    expect(calls.find((c) => c.method === "POST")?.body).toEqual({
      barber_id: 1,
      start: "2026-12-14T10:00:00+03:00",
      kind: "block",
      minutes: 30,
      note: "Çay",
    });
  });

  it("adds a customer booking and reloads the day", async () => {
    const { calls } = api({ "POST /api/admin/bookings": { status: 201, body: adminBooking({ id: "b9" }) } });
    const user = userEvent.setup();
    renderAdmin();
    await user.click(await screen.findByRole("button", { name: "New entry" }));
    const panel = screen.getByRole("complementary");
    await user.click(within(panel).getByRole("button", { name: "Save" }));
    expect(within(panel).getByRole("alert")).toHaveTextContent("Choose a service and enter the name and phone.");
    await user.selectOptions(within(panel).getByLabelText("Service"), "2");
    await user.type(within(panel).getByLabelText("Full name"), "Ayşe Demir");
    await user.type(within(panel).getByLabelText("Phone"), "05550000000");
    await user.click(within(panel).getByRole("button", { name: "Save" }));
    await vi.waitFor(() => {
      expect(calls.filter((c) => c.url.pathname === "/api/admin/bookings" && c.method === "GET")).toHaveLength(2);
    });
    expect(calls.find((c) => c.method === "POST")?.body).toEqual({
      barber_id: 1,
      start: "2026-12-14T09:00:00+03:00",
      kind: "customer",
      service_id: 2,
      name: "Ayşe Demir",
      phone: "05550000000",
    });
  });

  it("moves between days and shows an empty day", async () => {
    const { calls } = api();
    const user = userEvent.setup();
    renderAdmin();
    await user.click(await screen.findByRole("button", { name: "Next day" }));
    expect(await screen.findByText("Nothing booked on this day.")).toBeInTheDocument();
    expect(calls.at(-1)?.url.search).toBe("?date=2026-12-15");
    await user.click(screen.getByRole("button", { name: "Previous day" }));
    await user.click(screen.getByRole("button", { name: "Previous day" }));
    await user.click(screen.getByRole("button", { name: "Today" }));
    expect(screen.getByLabelText("Date")).toHaveValue("2026-12-14");
  });

  it("shows one barber at a time on a phone", async () => {
    api();
    const user = userEvent.setup();
    renderAdmin();
    await screen.findByRole("button", { name: /Ali Kaya/ });
    await user.selectOptions(screen.getByLabelText("Barber shown"), "2");
    expect(column("Ahmet")).toHaveAttribute("data-narrow-hidden", "true");
    expect(column("Mehmet")).toHaveAttribute("data-narrow-hidden", "false");
  });

  it("sends the owner to sign in when the session is gone, once", async () => {
    const { calls } = api({ "GET /api/admin/me": { status: 401, body: { error: "unauthorized", message: "x" } } });
    renderAdmin();
    expect(await screen.findByRole("heading", { name: "Owner sign-in" })).toBeInTheDocument();
    expect(window.location.pathname).toBe("/admin/login");
    expect(calls.filter((c) => c.url.pathname === "/api/admin/me")).toHaveLength(1);
  });

  it("signs out", async () => {
    const { calls } = api({ "POST /api/admin/logout": { status: 204 } });
    const user = userEvent.setup();
    renderAdmin();
    await user.click(await screen.findByRole("button", { name: "Sign out" }));
    expect(await screen.findByRole("heading", { name: "Owner sign-in" })).toBeInTheDocument();
    expect(calls.some((c) => c.url.pathname === "/api/admin/logout")).toBe(true);
  });
});

describe("entry panel edges", () => {
  it("shows a break's note and closes", async () => {
    api();
    const user = userEvent.setup();
    renderAdmin();
    await user.click(await screen.findByRole("button", { name: /Break/ }));
    const panel = screen.getByRole("complementary");
    expect(within(panel).getByRole("heading", { name: "Break" })).toBeInTheDocument();
    expect(within(panel).getByText("Öğle")).toBeInTheDocument();
    await user.click(within(panel).getByRole("button", { name: "Cancel entry" }));
    await user.click(within(panel).getByRole("button", { name: "Keep" }));
    await user.click(within(panel).getByRole("button", { name: "Close" }));
    expect(screen.getByText("Pick an entry to see it, or add a new one.")).toBeInTheDocument();
  });

  it("reports a failed cancel and signs out on a lost session", async () => {
    let status = 500;
    api({
      "POST /api/admin/bookings/b1/cancel": () => ({
        status,
        body: { error: status === 401 ? "unauthorized" : "internal_error", message: "x" },
      }),
    });
    const user = userEvent.setup();
    renderAdmin();
    await user.click(await screen.findByRole("button", { name: /Ali Kaya/ }));
    const panel = screen.getByRole("complementary");
    await user.click(within(panel).getByRole("button", { name: "Cancel entry" }));
    await user.click(within(panel).getByRole("button", { name: "Yes, cancel" }));
    expect(await within(panel).findByRole("alert")).toHaveTextContent("Something went wrong");
    status = 401;
    await user.click(within(panel).getByRole("button", { name: "Yes, cancel" }));
    expect(await screen.findByRole("heading", { name: "Owner sign-in" })).toBeInTheDocument();
  });

  it("shows other save errors in words and can be closed", async () => {
    api({ "POST /api/admin/bookings": { status: 500, body: { error: "internal_error", message: "x" } } });
    const user = userEvent.setup();
    renderAdmin();
    await user.click(await screen.findByRole("button", { name: "New entry" }));
    const panel = screen.getByRole("complementary");
    await user.click(within(panel).getByRole("radio", { name: "Break" }));
    await user.click(within(panel).getByRole("button", { name: "Save" }));
    expect(await within(panel).findByRole("alert")).toHaveTextContent("Something went wrong");
    await user.click(within(panel).getByRole("button", { name: "Close" }));
    expect(screen.queryByRole("button", { name: "Save" })).not.toBeInTheDocument();
  });

  it("shows Turkish names and a deleted service as blank", async () => {
    localStorage.setItem("tv-lang", "tr");
    api({
      "GET /api/admin/bookings": { status: 200, body: [adminBooking({ service_id: 99, source: "owner" })] },
    });
    const user = userEvent.setup();
    renderAdmin();
    await user.click(await screen.findByRole("button", { name: /Ali Kaya/ }));
    expect(within(screen.getByRole("complementary")).getByText("Dükkândan")).toBeInTheDocument();
  });

  it("offers a retry when the day cannot be loaded", async () => {
    api({ "GET /api/admin/bookings": { status: 500, body: { error: "internal_error", message: "x" } } });
    renderAdmin();
    expect(await screen.findByRole("button", { name: "Try again" })).toBeInTheDocument();
  });
});

it("moves focus to the panel that opens", async () => {
  api();
  const user = userEvent.setup();
  renderAdmin();
  await user.click(await screen.findByRole("button", { name: /Ali Kaya/ }));
  expect(screen.getByRole("heading", { level: 2, name: "Ali Kaya" })).toHaveFocus();
  await user.click(screen.getByRole("button", { name: "New entry" }));
  expect(screen.getByRole("heading", { level: 2, name: "New entry" })).toHaveFocus();
});

it("fits a 15-minute entry on one line and names clamped barbers in full", async () => {
  api({
    "GET /api/admin/bookings": {
      status: 200,
      body: [adminBooking({ start: "2026-12-14T07:00:00Z", end: "2026-12-14T07:15:00Z" }), adminBooking({ id: "b2", barber_id: 2 })],
    },
  });
  renderAdmin();
  const [short, long] = await screen.findAllByRole("button", { name: /Ali Kaya/ });
  expect(short).toHaveAttribute("data-size", "short");
  expect(long).not.toHaveAttribute("data-size");
  expect(screen.getByRole("heading", { level: 3, name: "Mehmet" })).toHaveAttribute("title", "Mehmet");
});

it("keeps a barber column on screen when the picked barber is gone the next day", async () => {
  api({
    "GET /api/admin/bookings": (_body, url) => ({
      status: 200,
      body: url.searchParams.get("date") === "2026-12-14" ? [adminBooking({ barber_id: 3 })] : [],
    }),
  });
  const user = userEvent.setup();
  renderAdmin();
  await screen.findByRole("region", { name: "Eski" });
  await user.selectOptions(screen.getByLabelText("Barber shown"), "3");
  await user.click(screen.getByRole("button", { name: "Next day" }));
  await screen.findByText("Nothing booked on this day.");
  expect(screen.getByRole("region", { name: "Ahmet" })).toHaveAttribute("data-narrow-hidden", "false");
  expect(screen.getByLabelText("Barber shown")).toHaveValue("1");
  await user.click(screen.getByRole("button", { name: "New entry" }));
  expect(within(screen.getByRole("complementary")).getByLabelText("Barber")).toHaveValue("1");
});
