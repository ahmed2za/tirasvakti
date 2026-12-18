import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { LangProvider } from "../i18n";
import { BARBERS, BOOKING_ID, SERVICES, SHOP, mockApi } from "../test/api-mock";
import { App } from "./App";

function renderApp(path: string) {
  window.history.replaceState(null, "", path);
  return render(
    <LangProvider>
      <App />
    </LangProvider>,
  );
}

beforeEach(() => {
  mockApi({
    "GET /api/shop": { status: 200, body: SHOP },
    "GET /api/services": { status: 200, body: SERVICES },
    "GET /api/barbers": { status: 200, body: BARBERS },
  });
});
afterEach(() => {
  vi.unstubAllGlobals();
});

describe("App", () => {
  it("warns visitors on the public demo and points to the owner screens", async () => {
    localStorage.setItem("tv-lang", "en");
    mockApi({
      "GET /api/shop": { status: 200, body: { ...SHOP, demo: true } },
      "GET /api/services": { status: 200, body: SERVICES },
      "GET /api/barbers": { status: 200, body: BARBERS },
    });
    renderApp("/");
    const note = await screen.findByRole("note");
    expect(note).toHaveTextContent("This is a demo. Data resets every night, so do not enter a real name or phone.");
    await userEvent.click(screen.getByRole("link", { name: "Try the owner screens" }));
    expect(window.location.pathname).toBe("/admin/login");
    expect(screen.getByText(/demo@example\.com/)).toBeInTheDocument();
  });

  it("shows no demo note for a real shop", async () => {
    renderApp("/");
    await screen.findByRole("link", { name: "Usta Berber" });
    expect(screen.queryByRole("note")).not.toBeInTheDocument();
  });

  it("shows not found and links home without a reload", async () => {
    localStorage.setItem("tv-lang", "en");
    renderApp("/nope");
    expect(screen.getByRole("heading", { name: "This page does not exist." })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("link", { name: "Back to booking" }));
    expect(window.location.pathname).toBe("/");
    expect(await screen.findByRole("heading", { name: "Which service?" })).toBeInTheDocument();
  });

  it("leaves modified clicks to the browser", async () => {
    renderApp("/nope");
    const link = await screen.findByRole("link", { name: "Usta Berber" });
    const user = userEvent.setup();
    await user.keyboard("{Control>}");
    await user.click(link);
    expect(window.location.pathname).toBe("/nope");
  });

  it("switches the language with the TR | EN buttons", async () => {
    localStorage.setItem("tv-lang", "tr");
    renderApp("/nope");
    expect(screen.getByRole("heading", { name: "Bu sayfa bulunamadı." })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "EN" }));
    expect(screen.getByRole("button", { name: "EN" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("heading", { name: "This page does not exist." })).toBeInTheDocument();
  });

  it("routes to the privacy notice and the cancel page", async () => {
    localStorage.setItem("tv-lang", "en");
    renderApp("/kvkk");
    expect(await screen.findByRole("heading", { name: "Personal data" })).toBeInTheDocument();
    renderApp(`/r/${BOOKING_ID}`);
    expect(await screen.findByRole("heading", { name: "We could not find this booking." })).toBeInTheDocument();
  });

  it("offers a retry when the shop cannot be loaded", async () => {
    mockApi({ "GET /api/shop": { status: 503, body: { error: "unavailable", message: "x" } } });
    localStorage.setItem("tv-lang", "en");
    renderApp("/kvkk");
    expect(await screen.findByRole("button", { name: "Try again" })).toBeInTheDocument();
  });
});

it("skips to the content without touching the cancel token in the address", async () => {
  mockApi({
    "GET /api/shop": { status: 200, body: SHOP },
    "GET /api/services": { status: 200, body: SERVICES },
    "GET /api/barbers": { status: 200, body: BARBERS },
  });
  const user = userEvent.setup();
  renderApp(`/r/${BOOKING_ID}#secret-token`);
  await user.click(screen.getByRole("link", { name: /İçeriğe geç|Skip to content/ }));
  expect(window.location.hash).toBe("#secret-token");
  expect(screen.getByRole("main")).toHaveFocus();
});
