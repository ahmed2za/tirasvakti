import { act, renderHook } from "@testing-library/react";
import type { ReactNode } from "react";
import { describe, expect, it, vi } from "vitest";
import { en } from "./en";
import { LangProvider, initialLang, useLang } from "./index";
import { tr } from "./tr";

const wrapper = ({ children }: { children: ReactNode }) => <LangProvider>{children}</LangProvider>;

describe("initialLang", () => {
  it("prefers the saved choice", () => {
    localStorage.setItem("tv-lang", "en");
    expect(initialLang("tr-TR")).toBe("en");
  });

  it("uses English only for English browsers and ignores junk", () => {
    expect(initialLang("en-GB")).toBe("en");
    expect(initialLang("de-DE")).toBe("tr");
    localStorage.setItem("tv-lang", "fr");
    expect(initialLang("tr")).toBe("tr");
  });
});

describe("useLang", () => {
  it("switches, saves and updates <html lang>", () => {
    vi.spyOn(navigator, "language", "get").mockReturnValue("tr-TR");
    const { result } = renderHook(() => useLang(), { wrapper });
    expect(result.current.lang).toBe("tr");
    expect(document.documentElement.lang).toBe("tr");
    expect(result.current.t("lang.switch")).toBe(tr["lang.switch"]);
    act(() => {
      result.current.setLang("en");
    });
    expect(result.current.t("lang.switch")).toBe(en["lang.switch"]);
    expect(document.documentElement.lang).toBe("en");
    expect(localStorage.getItem("tv-lang")).toBe("en");
  });

  it("fills in named values", () => {
    const { result } = renderHook(() => useLang(), { wrapper });
    expect(result.current.t("service.duration", { min: "30" })).toBe("30 dk");
  });

  it("needs the provider", () => {
    vi.spyOn(console, "error").mockImplementation(() => undefined);
    expect(() => renderHook(() => useLang())).toThrow(/LangProvider/);
  });
});

it("has the same keys in both languages", () => {
  expect(Object.keys(en).sort()).toEqual(Object.keys(tr).sort());
});

describe("blocked storage", () => {
  it("still picks and switches a language when localStorage throws", () => {
    const blocked = () => {
      throw new DOMException("blocked", "SecurityError");
    };
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(blocked);
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(blocked);
    try {
      expect(initialLang("en-US")).toBe("en");
      const { result } = renderHook(() => useLang(), { wrapper });
      act(() => {
        result.current.setLang("tr");
      });
      expect(result.current.lang).toBe("tr");
    } finally {
      vi.restoreAllMocks();
    }
  });
});
