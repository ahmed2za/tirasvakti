import { act, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { LangProvider } from "../../i18n";
import { BARBERS, BOOKING_ID, SERVICES, SHOP, mockApi } from "../../test/api-mock";
import type { Reply } from "../../test/api-mock";
import { BookPage } from "./BookPage";

// 08:00 in Istanbul on Monday 14 December 2026.
const NOW = new Date("2026-12-14T05:00:00Z");
const SLOTS = ["2026-12-14T08:00:00Z", "2026-12-14T08:30:00Z"];

function created(body: unknown): Reply {
  const { start } = body as { start: string };
  return {
    status: 201,
    body: {
      booking: { id: BOOKING_ID, barber_id: 2, service_id: 1, start, end: start, status: "active" },
      cancel_token: "secret-token",
    },
  };
}

function api(overrides: Record<string, Reply | ((body: unknown) => Reply)> = {}) {
  return mockApi({
    "GET /api/services": { status: 200, body: SERVICES },
    "GET /api/barbers": { status: 200, body: BARBERS },
    "GET /api/availability": { status: 200, body: { date: "2026-12-14", starts: SLOTS } },
    "POST /api/bookings": created,
    ...overrides,
  });
}

function renderPage() {
  return render(
    <LangProvider>
      <BookPage shop={SHOP} />
    </LangProvider>,
  );
}

beforeEach(() => {
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(NOW);
  localStorage.setItem("tv-lang", "en");
});
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

async function toDetails(user: ReturnType<typeof userEvent.setup>) {
  await user.click(await screen.findByRole("button", { name: /Haircut/ }));
  await user.click(screen.getByRole("button", { name: /No preference/ }));
  await user.click(await screen.findByRole("button", { name: "11:00" }));
}

describe("BookPage", () => {
  it("books from service to receipt", async () => {
    const { calls } = api();
    const user = userEvent.setup();
    renderPage();
    expect(screen.getByRole("heading", { level: 1, name: "Usta Berber" })).toBeInTheDocument();
    await toDetails(user);
    expect(calls.find((c) => c.url.pathname === "/api/availability")?.url.search).toBe(
      "?service_id=1&date=2026-12-14",
    );
    await user.type(screen.getByLabelText("Full name"), "Ali Kaya");
    await user.type(screen.getByLabelText("Mobile phone"), "0555 111 22 33");
    await user.click(screen.getByRole("button", { name: "Confirm booking" }));

    const receipt = await screen.findByRole("region", { name: "You're booked" });
    expect(within(receipt).getByText("Haircut")).toBeInTheDocument();
    expect(within(receipt).getByText("Mehmet")).toBeInTheDocument();
    expect(within(receipt).getByText("11:00")).toBeInTheDocument();
    expect(within(receipt).getByText("Monday, 14 December 2026")).toBeInTheDocument();
    expect(within(receipt).getByText("₺250")).toBeInTheDocument();
    const link = `http://localhost:3000/r/${BOOKING_ID}#secret-token`;
    expect(within(receipt).getByText(link)).toBeInTheDocument();
    const saved = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => undefined);
    const create = vi.fn<(file: Blob) => string>(() => "blob:ics");
    vi.stubGlobal("URL", Object.assign(URL, { createObjectURL: create, revokeObjectURL: vi.fn() }));
    await user.click(within(receipt).getByRole("button", { name: "Add to calendar" }));
    const file = create.mock.calls[0]?.[0] as Blob;
    expect(file.type).toBe("text/calendar;charset=utf-8");
    expect(await file.text()).toContain("BEGIN:VCALENDAR");
    expect(saved.mock.contexts[0]).toMatchObject({ href: "blob:ics", download: "randevu.ics" });
    saved.mockRestore();
    expect(calls.find((c) => c.method === "POST")?.body).toEqual({
      service_id: 1,
      barber_id: null,
      start: SLOTS[0],
      name: "Ali Kaya",
      phone: "0555 111 22 33",
    });

    await user.click(within(receipt).getByRole("button", { name: "Copy link" }));
    expect(await navigator.clipboard.readText()).toBe(link);
    expect(within(receipt).getByRole("button", { name: "Copied" })).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Book another" }));
    expect(screen.getByRole("heading", { name: "Which service?" })).toHaveFocus();
  });

  it("returns to the time step on a taken slot and keeps the details", async () => {
    const { calls } = api({
      "POST /api/bookings": { status: 409, body: { error: "slot_unavailable", message: "taken" } },
    });
    const user = userEvent.setup();
    renderPage();
    await toDetails(user);
    await user.type(screen.getByLabelText("Full name"), "Ali Kaya");
    await user.type(screen.getByLabelText("Mobile phone"), "05551112233");
    await user.click(screen.getByRole("button", { name: "Confirm booking" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("That time was just taken");
    expect(screen.getByRole("heading", { name: "Pick a day and time" })).toBeInTheDocument();
    await screen.findByRole("button", { name: "11:30" });
    expect(calls.filter((c) => c.url.pathname === "/api/availability")).toHaveLength(2);
    await user.click(screen.getByRole("button", { name: "11:30" }));
    expect(screen.getByLabelText("Full name")).toHaveValue("Ali Kaya");
    expect(screen.getByLabelText("Mobile phone")).toHaveValue("05551112233");
  });

  it("translates errors and asks for both fields", async () => {
    api({ "POST /api/bookings": { status: 409, body: { error: "daily_limit", message: "x" } } });
    const user = userEvent.setup();
    renderPage();
    await toDetails(user);
    await user.click(screen.getByRole("button", { name: "Confirm booking" }));
    expect(screen.getByRole("alert")).toHaveTextContent("Please enter your name and phone number.");
    expect(screen.getByLabelText("Full name")).toHaveAttribute("aria-invalid", "true");
    await user.type(screen.getByLabelText("Full name"), "Ali Kaya");
    await user.type(screen.getByLabelText("Mobile phone"), "05551112233");
    await user.click(screen.getByRole("button", { name: "Confirm booking" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "This phone number already has a booking on that day.",
    );
  });

  it("shows an empty day, other days and the way back", async () => {
    const { calls } = api({
      "GET /api/availability": { status: 200, body: { date: "2026-12-14", starts: [] } },
    });
    const user = userEvent.setup();
    renderPage();
    await user.click(await screen.findByRole("button", { name: /Beard trim/ }));
    await user.click(screen.getByRole("button", { name: /Ahmet/ }));
    expect(await screen.findByText("No free times left on this day. Pick another day.")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Tuesday, 15 December 2026" }));
    expect(screen.getByRole("button", { name: "Tuesday, 15 December 2026" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    expect(calls.at(-1)?.url.search).toBe("?service_id=2&date=2026-12-15&barber_id=1");
    await user.click(screen.getByRole("button", { name: "Back" }));
    expect(await screen.findByRole("heading", { name: "Choose your barber" })).toHaveFocus();
    await user.click(screen.getByRole("button", { name: "Back" }));
    expect(await screen.findByRole("heading", { name: "Which service?" })).toBeInTheDocument();
  });

  it("offers a retry when loading fails", async () => {
    let fail = true;
    api({
      "GET /api/services": () =>
        fail ? { status: 500, body: { error: "internal_error", message: "x" } } : { status: 200, body: SERVICES },
    });
    const user = userEvent.setup();
    renderPage();
    expect(await screen.findByRole("alert")).toHaveTextContent("Something went wrong");
    fail = false;
    await user.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByRole("button", { name: /Haircut/ })).toBeInTheDocument();
  });

  it("can be booked with the keyboard alone", async () => {
    api();
    const user = userEvent.setup();
    renderPage();
    await screen.findByRole("button", { name: /Haircut/ });
    await user.tab();
    expect(screen.getByRole("button", { name: /Haircut/ })).toHaveFocus();
    await user.keyboard("{Enter}");
    await user.tab();
    expect(screen.getByRole("button", { name: /No preference/ })).toHaveFocus();
    await user.keyboard(" ");
    await screen.findByRole("button", { name: "11:00" });
    screen.getByRole("button", { name: "11:00" }).focus();
    await user.keyboard("{Enter}");
    await user.tab();
    expect(screen.getByLabelText("Full name")).toHaveFocus();
    await user.keyboard("Ali Kaya");
    await user.tab();
    await user.keyboard("05551112233{Enter}");
    expect(await screen.findByRole("region", { name: "You're booked" })).toBeInTheDocument();
  });
});

it("books in Turkish without shop details", async () => {
  localStorage.setItem("tv-lang", "tr");
  api();
  const user = userEvent.setup();
  render(
    <LangProvider>
      <BookPage shop={null} />
    </LangProvider>,
  );
  await user.click(await screen.findByRole("button", { name: /Saç kesimi/ }));
  await user.click(screen.getByRole("button", { name: /Mehmet/ }));
  await user.click(await screen.findByRole("button", { name: "11:00" }));
  expect(screen.getByText("Mehmet")).toBeInTheDocument();
  await user.type(screen.getByLabelText("Ad soyad"), "Ali Kaya");
  await user.type(screen.getByLabelText("Cep telefonu"), "05551112233");
  await user.click(screen.getByRole("button", { name: "Randevuyu onayla" }));
  const receipt = await screen.findByRole("region", { name: "Randevunuz alındı" });
  expect(within(receipt).getByText("14 Aralık 2026 Pazartesi")).toBeInTheDocument();
  expect(within(receipt).getByText("Saç kesimi")).toBeInTheDocument();
  expect(screen.queryByRole("heading", { level: 1 })).not.toBeInTheDocument();
});

it("explains a rejected name or phone in those words", async () => {
  api({ "POST /api/bookings": { status: 422, body: { error: "invalid_input", message: "x" } } });
  const user = userEvent.setup();
  renderPage();
  await toDetails(user);
  await user.type(screen.getByLabelText("Full name"), "A");
  await user.type(screen.getByLabelText("Mobile phone"), "123");
  await user.click(screen.getByRole("button", { name: "Confirm booking" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("Please check your name and phone number.");
});

describe("review follow-ups", () => {
  it("starts again from the service when the shop removed the choice meanwhile", async () => {
    const { calls } = api({ "POST /api/bookings": { status: 404, body: { error: "not_found", message: "x" } } });
    const user = userEvent.setup();
    renderPage();
    await toDetails(user);
    await user.type(screen.getByLabelText("Full name"), "Ali Kaya");
    await user.type(screen.getByLabelText("Mobile phone"), "05551112233");
    await user.click(screen.getByRole("button", { name: "Confirm booking" }));
    expect(await screen.findByRole("heading", { name: "Which service?" })).toHaveFocus();
    expect(screen.getByRole("alert")).toHaveTextContent("no longer available");
    expect(calls.filter((c) => c.url.pathname === "/api/services")).toHaveLength(2);
  });

  it("moves the 14 days on after midnight when the tab comes back", async () => {
    vi.setSystemTime(new Date("2026-12-14T20:50:00Z"));
    const { calls } = api();
    const user = userEvent.setup();
    renderPage();
    await user.click(await screen.findByRole("button", { name: /Haircut/ }));
    await user.click(screen.getByRole("button", { name: /No preference/ }));
    expect(screen.getByRole("button", { name: "Monday, 14 December 2026" })).toHaveAttribute("aria-pressed", "true");
    vi.setSystemTime(new Date("2026-12-14T21:10:00Z"));
    act(() => {
      document.dispatchEvent(new Event("visibilitychange"));
    });
    expect(screen.queryByRole("button", { name: "Monday, 14 December 2026" })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Tuesday, 15 December 2026" })).toHaveAttribute("aria-pressed", "true");
    await vi.waitFor(() => {
      expect(calls.at(-1)?.url.searchParams.get("date")).toBe("2026-12-15");
    });
  });

  it("tells the customer when copying the link did not work", async () => {
    api();
    const user = userEvent.setup();
    vi.spyOn(navigator.clipboard, "writeText").mockRejectedValue(new DOMException("denied", "NotAllowedError"));
    renderPage();
    await toDetails(user);
    await user.type(screen.getByLabelText("Full name"), "Ali Kaya");
    await user.type(screen.getByLabelText("Mobile phone"), "05551112233");
    await user.click(screen.getByRole("button", { name: "Confirm booking" }));
    await user.click(await screen.findByRole("button", { name: "Copy link" }));
    expect(await screen.findByRole("status")).toHaveTextContent("Copying did not work. Select the link above and copy it.");
  });
});

describe("browser back", () => {
  it("goes one booking step back and keeps what was picked", async () => {
    api();
    const user = userEvent.setup();
    renderPage();
    await toDetails(user);
    await user.type(screen.getByLabelText("Full name"), "Ali Kaya");
    act(() => {
      window.history.back();
    });
    expect(await screen.findByRole("heading", { name: "Pick a day and time" })).toHaveFocus();
    act(() => {
      window.history.back();
    });
    expect(await screen.findByRole("heading", { name: "Choose your barber" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /No preference/ }));
    await user.click(await screen.findByRole("button", { name: "11:00" }));
    expect(screen.getByLabelText("Full name")).toHaveValue("Ali Kaya");
  });

  it("leaves a saved booking for a fresh start instead of reopening the form", async () => {
    api();
    const user = userEvent.setup();
    renderPage();
    await toDetails(user);
    await user.type(screen.getByLabelText("Full name"), "Ali Kaya");
    await user.type(screen.getByLabelText("Mobile phone"), "05551112233");
    await user.click(screen.getByRole("button", { name: "Confirm booking" }));
    await screen.findByRole("region", { name: "You're booked" });
    act(() => {
      window.history.back();
    });
    expect(await screen.findByRole("heading", { name: "Which service?" })).toBeInTheDocument();
    expect(window.history.state).toBeNull();
  });
});
