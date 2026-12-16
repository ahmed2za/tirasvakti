import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { LangProvider } from "../i18n";
import { App } from "./App";

function renderApp(path: string) {
  window.history.replaceState(null, "", path);
  return render(
    <LangProvider>
      <App />
    </LangProvider>,
  );
}

describe("App", () => {
  it("shows not found and links home without a reload", async () => {
    localStorage.setItem("tv-lang", "en");
    renderApp("/nope");
    expect(screen.getByRole("heading", { name: "This page does not exist." })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("link", { name: "Back to booking" }));
    expect(window.location.pathname).toBe("/");
    expect(screen.queryByRole("heading")).not.toBeInTheDocument();
  });

  it("leaves modified clicks to the browser", async () => {
    renderApp("/nope");
    const link = screen.getByRole("link", { name: "Randevu" });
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
});
