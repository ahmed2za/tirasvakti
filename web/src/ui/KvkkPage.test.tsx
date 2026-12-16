import { render, screen } from "@testing-library/react";
import { expect, it } from "vitest";
import { LangProvider } from "../i18n";
import { SHOP } from "../test/api-mock";
import { KvkkPage } from "./KvkkPage";

it("names the shop, the data, the 30 days and how to reach the shop", () => {
  localStorage.setItem("tv-lang", "tr");
  render(
    <LangProvider>
      <KvkkPage shop={SHOP} />
    </LangProvider>,
  );
  expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Kişisel verilerin korunması");
  expect(screen.getByText(/Usta Berber/)).toBeInTheDocument();
  expect(screen.getByText(/30 gün/)).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "0446 000 00 00" })).toHaveAttribute("href", "tel:04460000000");
});
