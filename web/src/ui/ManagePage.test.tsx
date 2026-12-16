import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { LangProvider } from "../i18n";
import { BARBERS, BOOKING_ID, SERVICES, SHOP, mockApi } from "../test/api-mock";
import { ManagePage } from "./ManagePage";

const NOW = new Date("2026-12-14T05:00:00Z");
const booking = (start: string, status = "active") => ({
  booking: { id: BOOKING_ID, barber_id: 1, service_id: 1, start, end: start, status },
});

function renderPage(hash: string) {
  window.history.replaceState(null, "", `/r/${BOOKING_ID}${hash}`);
  return render(
    <LangProvider>
      <ManagePage id={BOOKING_ID} shop={SHOP} />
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

const lists = {
  "GET /api/services": { status: 200, body: SERVICES },
  "GET /api/barbers": { status: 200, body: BARBERS },
};

describe("ManagePage", () => {
  it("without the token says not found and asks nothing", async () => {
    const { fetchMock } = mockApi(lists);
    renderPage("");
    expect(await screen.findByRole("heading", { name: "We could not find this booking." })).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("a wrong token says not found", async () => {
    mockApi({ ...lists, [`POST /api/bookings/${BOOKING_ID}/view`]: { status: 404, body: { error: "not_found", message: "x" } } });
    renderPage("#wrong");
    expect(await screen.findByRole("heading", { name: "We could not find this booking." })).toBeInTheDocument();
  });

  it("shows the booking and cancels after a second confirm", async () => {
    const { calls } = mockApi({
      ...lists,
      [`POST /api/bookings/${BOOKING_ID}/view`]: { status: 200, body: booking("2026-12-14T09:00:00Z") },
      [`POST /api/bookings/${BOOKING_ID}/cancel`]: { status: 200, body: booking("2026-12-14T09:00:00Z", "cancelled") },
    });
    const user = userEvent.setup();
    renderPage("#secret-token");
    expect(await screen.findByText("12:00")).toBeInTheDocument();
    expect(screen.getByText("Ahmet")).toBeInTheDocument();
    for (const call of calls) expect(call.url.href).not.toContain("secret-token");
    expect(calls.find((c) => c.url.pathname.endsWith("/view"))?.body).toEqual({ token: "secret-token" });

    await user.click(screen.getByRole("button", { name: "Cancel this booking" }));
    await user.click(screen.getByRole("button", { name: "Keep it" }));
    await user.click(screen.getByRole("button", { name: "Cancel this booking" }));
    await user.click(screen.getByRole("button", { name: "Yes, cancel" }));
    expect(await screen.findByText("This booking is cancelled.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Cancel this booking" })).not.toBeInTheDocument();
  });

  it("explains when it is too late to cancel", async () => {
    mockApi({
      ...lists,
      [`POST /api/bookings/${BOOKING_ID}/view`]: { status: 200, body: booking("2026-12-14T09:00:00Z") },
      [`POST /api/bookings/${BOOKING_ID}/cancel`]: { status: 409, body: { error: "cancel_window_closed", message: "x" } },
    });
    const user = userEvent.setup();
    renderPage("#secret-token");
    await user.click(await screen.findByRole("button", { name: "Cancel this booking" }));
    await user.click(screen.getByRole("button", { name: "Yes, cancel" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("less than 2 hours");
    expect(screen.getByRole("link", { name: /0446 000 00 00/ })).toHaveAttribute("href", "tel:04460000000");
    expect(screen.queryByRole("button", { name: "Cancel this booking" })).not.toBeInTheDocument();
  });
});

it("shows a booking whose service was removed, in Turkish", async () => {
  localStorage.setItem("tv-lang", "tr");
  mockApi({
    ...lists,
    [`POST /api/bookings/${BOOKING_ID}/view`]: {
      status: 200,
      body: { booking: { ...booking("2026-12-14T09:00:00Z", "cancelled").booking, service_id: 9, barber_id: 9 } },
    },
  });
  renderPage("#secret-token");
  expect(await screen.findByText("Bu randevu iptal edildi.")).toBeInTheDocument();
  expect(screen.getByText("14 Aralık 2026 Pazartesi")).toBeInTheDocument();
});

it("offers a retry when the server fails", async () => {
  mockApi({ ...lists, [`POST /api/bookings/${BOOKING_ID}/view`]: { status: 500, body: { error: "internal_error", message: "x" } } });
  renderPage("#secret-token");
  expect(await screen.findByRole("button", { name: "Try again" })).toBeInTheDocument();
});

describe("changed cancel links", () => {
  it("says not found for a broken percent sequence instead of crashing", async () => {
    const { fetchMock } = mockApi(lists);
    renderPage("#abc%");
    expect(await screen.findByRole("heading", { name: "We could not find this booking." })).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("says not found for a token the server would not even read", async () => {
    const { fetchMock } = mockApi(lists);
    renderPage(`#${"a".repeat(201)}`);
    expect(await screen.findByRole("heading", { name: "We could not find this booking." })).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("treats a rejected token as not found", async () => {
    mockApi({ ...lists, [`POST /api/bookings/${BOOKING_ID}/view`]: { status: 422, body: { error: "invalid_input", message: "x" } } });
    renderPage("#short");
    expect(await screen.findByRole("heading", { name: "We could not find this booking." })).toBeInTheDocument();
  });
});
