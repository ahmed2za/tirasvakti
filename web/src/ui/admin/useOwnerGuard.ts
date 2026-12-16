import { useEffect } from "react";
import { navigate } from "../../router";
import type { Loaded } from "../useLoad";

/** A lost or expired session sends the owner to sign in; the login page itself never checks. */
export function toLogin(code: string): boolean {
  if (code !== "unauthorized") return false;
  navigate("/admin/login", { replace: true });
  return true;
}

export function useOwnerGuard(...states: Loaded<unknown>[]): void {
  const lost = states.some((s) => s.status === "error" && s.code === "unauthorized");
  useEffect(() => {
    if (lost) toLogin("unauthorized");
  }, [lost]);
}
