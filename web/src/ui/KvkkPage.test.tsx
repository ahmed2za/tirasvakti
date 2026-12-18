import { render, screen } from "@testing-library/react";
import { expect, it } from "vitest";
import { LangProvider } from "../i18n";
import { SHOP } from "../test/api-mock";
import { KvkkPage } from "./KvkkPage";

it("covers what KVKK article 10 asks a notice to say", () => {
  localStorage.setItem("tv-lang", "tr");
  render(
    <LangProvider>
      <KvkkPage shop={SHOP} />
    </LangProvider>,
  );
  expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Kişisel verilerin korunması");
  expect(screen.getByText(/Usta Berber/)).toBeInTheDocument();
  expect(screen.getByText(/Usta Berber \(Cumhuriyet Cad\. 12, Erzincan\)/)).toBeInTheDocument();
  expect(screen.getByText(/5\/2-c/)).toBeInTheDocument();
  expect(screen.getByText(/30 gün/)).toHaveTextContent("yedeklerde en fazla 7 gün");
  expect(screen.getByText(/IP adresiniz/)).toBeInTheDocument();
  expect(screen.getByText(/yazılı olarak/)).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "0446 000 00 00" })).toHaveAttribute("href", "tel:04460000000");
});
