import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { LangProvider } from "../../i18n";
import { mockApi } from "../../test/api-mock";
import { LoginPage } from "./LoginPage";

function renderPage() {
  window.history.replaceState(null, "", "/admin/login");
  return render(
    <LangProvider>
      <LoginPage />
    </LangProvider>,
  );
}

async function signIn(password: string) {
  const user = userEvent.setup();
  await user.type(screen.getByLabelText("Email"), "owner@example.com");
  await user.type(screen.getByLabelText("Password"), password);
  await user.click(screen.getByRole("button", { name: "Sign in" }));
}

beforeEach(() => {
  localStorage.setItem("tv-lang", "en");
});
afterEach(() => {
  vi.unstubAllGlobals();
});

describe("LoginPage", () => {
  it("signs in and opens the day book", async () => {
    const { calls } = mockApi({ "POST /api/admin/login": { status: 204 } });
    renderPage();
    await signIn("correct horse battery");
    await vi.waitFor(() => {
      expect(window.location.pathname).toBe("/admin");
    });
    expect(calls[0]?.body).toEqual({ email: "owner@example.com", password: "correct horse battery" });
  });

  it("says when the password is wrong or tries ran out", async () => {
    let code = "invalid_credentials";
    mockApi({ "POST /api/admin/login": () => ({ status: code === "rate_limited" ? 429 : 401, body: { error: code, message: "x" } }) });
    renderPage();
    await signIn("nope");
    expect(await screen.findByRole("alert")).toHaveTextContent("Wrong email or password.");
    code = "rate_limited";
    await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Too many attempts");
    expect(window.location.pathname).toBe("/admin/login");
  });
});
