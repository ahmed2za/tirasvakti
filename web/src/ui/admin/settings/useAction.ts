import { useState } from "react";
import { ApiError } from "../../../api/client";
import type { Clash } from "../../../api/types";
import { codeOf } from "../../useLoad";
import { toLogin } from "../useOwnerGuard";

export type Outcome = null | "saved" | { code: string; clashes: Clash[]; message?: string };

function clashesOf(error: unknown): Clash[] {
  if (error instanceof ApiError && typeof error.body === "object" && error.body !== null && "bookings" in error.body) {
    return error.body.bookings as Clash[];
  }
  return [];
}

/** Runs one owner change and keeps what the section should say about it. */
export function useAction() {
  const [outcome, setOutcome] = useState<Outcome>(null);
  const [busy, setBusy] = useState(false);

  async function run(change: () => Promise<void>, saved = false): Promise<boolean> {
    setBusy(true);
    setOutcome(null);
    try {
      await change();
      setOutcome(saved ? "saved" : null);
      return true;
    } catch (caught) {
      const code = codeOf(caught);
      if (!toLogin(code)) setOutcome({ code, clashes: clashesOf(caught) });
      return false;
    } finally {
      setBusy(false);
    }
  }

  const refuse = (message: string) => {
    setOutcome({ code: "check", clashes: [], message });
  };
  return { outcome, busy, run, refuse };
}
