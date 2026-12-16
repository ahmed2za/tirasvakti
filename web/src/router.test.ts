import { act, renderHook } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { matchRoute, navigate, useRoute } from "./router";

describe("matchRoute", () => {
  it("knows every page", () => {
    expect(matchRoute("/")).toEqual({ name: "book" });
    expect(matchRoute("/kvkk")).toEqual({ name: "kvkk" });
    expect(matchRoute("/admin/login")).toEqual({ name: "login" });
    expect(matchRoute("/admin")).toEqual({ name: "admin" });
    expect(matchRoute("/admin/")).toEqual({ name: "admin" });
    expect(matchRoute("/r/0b8f2c3e-9a1d-4c5e-8f00-1234567890ab")).toEqual({
      name: "booking",
      id: "0b8f2c3e-9a1d-4c5e-8f00-1234567890ab",
    });
  });

  it("sends unknown and malformed paths to not found", () => {
    expect(matchRoute("/r/not-a-uuid")).toEqual({ name: "notFound" });
    expect(matchRoute("/r/")).toEqual({ name: "notFound" });
    expect(matchRoute("/admin/x")).toEqual({ name: "notFound" });
  });
});

describe("useRoute", () => {
  it("follows navigate and the back button", () => {
    const { result } = renderHook(() => useRoute());
    expect(result.current).toEqual({ name: "book" });
    act(() => {
      navigate("/kvkk");
    });
    expect(result.current).toEqual({ name: "kvkk" });
    expect(window.location.pathname).toBe("/kvkk");
    act(() => {
      window.history.replaceState(null, "", "/admin");
      window.dispatchEvent(new PopStateEvent("popstate"));
    });
    expect(result.current).toEqual({ name: "admin" });
  });
});
