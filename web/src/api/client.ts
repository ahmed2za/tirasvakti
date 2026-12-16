export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    /** The parsed error body; a 409 conflicting_bookings carries the clashing bookings here. */
    readonly body?: unknown,
  ) {
    super(`${String(status)} ${code}`);
    this.name = "ApiError";
  }
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const init: RequestInit = {
    method,
    credentials: "same-origin",
    headers:
      body === undefined
        ? { Accept: "application/json" }
        : { Accept: "application/json", "Content-Type": "application/json" },
  };
  if (body !== undefined) init.body = JSON.stringify(body);
  let response: Response;
  try {
    response = await fetch(path, init);
  } catch {
    throw new ApiError(0, "network");
  }
  const text = await response.text();
  if (!response.ok) {
    throw new ApiError(response.status, errorCode(text) ?? `http_${String(response.status)}`, parse(text));
  }
  return (text === "" ? undefined : JSON.parse(text)) as T;
}

function errorCode(text: string): string | undefined {
  try {
    const parsed: unknown = JSON.parse(text);
    if (typeof parsed === "object" && parsed !== null && "error" in parsed) {
      const { error } = parsed;
      if (typeof error === "string") return error;
    }
  } catch {
    // Not JSON: a proxy page or a crash; the status code is all we know.
  }
  return undefined;
}

export const api = {
  get: <T>(path: string) => request<T>("GET", path),
  post: <T>(path: string, body: unknown) => request<T>("POST", path, body),
  put: <T>(path: string, body: unknown) => request<T>("PUT", path, body),
  patch: <T>(path: string, body: unknown) => request<T>("PATCH", path, body),
  del: <T>(path: string) => request<T>("DELETE", path),
};

function parse(text: string): unknown {
  try {
    return JSON.parse(text);
  } catch {
    return undefined;
  }
}
