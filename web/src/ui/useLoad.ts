import { useCallback, useEffect, useState } from "react";
import { ApiError } from "../api/client";

export type Loaded<T> =
  | { status: "loading" }
  | { status: "error"; code: string }
  | { status: "ready"; data: T };

export function codeOf(error: unknown): string {
  return error instanceof ApiError ? error.code : "generic";
}

/** Runs `load` whenever its identity changes (wrap it in useCallback); retry runs it again. */
export function useLoad<T>(load: () => Promise<T>): [Loaded<T>, () => void] {
  const [attempt, setAttempt] = useState(0);
  const [settled, setSettled] = useState<{ load: () => Promise<T>; attempt: number; value: Loaded<T> } | null>(
    null,
  );

  useEffect(() => {
    let live = true;
    load().then(
      (data) => {
        if (live) setSettled({ load, attempt, value: { status: "ready", data } });
      },
      (error: unknown) => {
        if (live) setSettled({ load, attempt, value: { status: "error", code: codeOf(error) } });
      },
    );
    return () => {
      live = false;
    };
  }, [load, attempt]);

  const retry = useCallback(() => {
    setAttempt((n) => n + 1);
  }, []);
  // A result for an older request is stale: show loading until the current one settles.
  const current =
    settled !== null && settled.load === load && settled.attempt === attempt
      ? settled.value
      : ({ status: "loading" } as const);
  return [current, retry];
}
