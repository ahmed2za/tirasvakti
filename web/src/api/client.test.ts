import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, api } from "./client";

function reply(status: number, body?: unknown): Response {
  return new Response(body === undefined ? null : JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("api", () => {
  it("gets JSON", async () => {
    const fetchMock = vi.fn().mockResolvedValue(reply(200, [{ id: 1 }]));
    vi.stubGlobal("fetch", fetchMock);
    await expect(api.get("/api/services")).resolves.toEqual([{ id: 1 }]);
    expect(fetchMock).toHaveBeenCalledWith("/api/services", {
      method: "GET",
      credentials: "same-origin",
      headers: { Accept: "application/json" },
    });
  });

  it("posts JSON and accepts an empty answer", async () => {
    const fetchMock = vi.fn().mockResolvedValue(reply(204));
    vi.stubGlobal("fetch", fetchMock);
    await expect(api.post("/api/admin/logout", {})).resolves.toBeUndefined();
    expect(fetchMock).toHaveBeenCalledWith("/api/admin/logout", {
      method: "POST",
      credentials: "same-origin",
      headers: { Accept: "application/json", "Content-Type": "application/json" },
      body: "{}",
    });
  });

  it("sends PUT, PATCH and DELETE", async () => {
    const fetchMock = vi.fn().mockImplementation(() => Promise.resolve(reply(200, {})));
    vi.stubGlobal("fetch", fetchMock);
    await api.put("/a", { x: 1 });
    await api.patch("/b", { y: 2 });
    await api.del("/c");
    expect(fetchMock.mock.calls.map((c: unknown[]) => (c[1] as RequestInit).method)).toEqual([
      "PUT",
      "PATCH",
      "DELETE",
    ]);
  });

  it("turns error answers into ApiError with the code", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(reply(409, { error: "slot_unavailable", message: "taken" })),
    );
    const error: unknown = await api.post("/api/bookings", {}).catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ status: 409, code: "slot_unavailable" });
  });

  it("names the status when the body is not ours", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response("<html>", { status: 502 })));
    await expect(api.get("/api/shop")).rejects.toMatchObject({ status: 502, code: "http_502" });
  });

  it("reports a lost connection as network", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
    await expect(api.get("/api/shop")).rejects.toMatchObject({ status: 0, code: "network" });
  });
});
