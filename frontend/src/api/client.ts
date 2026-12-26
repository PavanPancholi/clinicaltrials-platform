import type { Session } from "./types";

const BASE = "/api/v1";

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
  }
}

/**
 * The access token lives only in memory, where a script injected through a dependency cannot read it
 * back later from storage. After a page reload, the HttpOnly refresh cookie gets a new one.
 */
let accessToken: string | null = null;
let onSessionChange: (session: Session | null) => void = () => {};
let pendingRefresh: Promise<Session | null> | null = null;

export function setSession(session: Session | null): void {
  accessToken = session?.access_token ?? null;
  onSessionChange(session);
}

export function subscribeToSession(listener: (session: Session | null) => void): void {
  onSessionChange = listener;
}

/**
 * Refresh tokens work once, so two refreshes at the same time would look like a stolen token and end
 * the session. Within a tab, callers share one request; between tabs, a browser lock queues them.
 */
export function refreshSession(): Promise<Session | null> {
  pendingRefresh ??= withLock(async () => {
    const response = await fetch(`${BASE}/auth/refresh`, { method: "POST" });
    if (response.status === 401) return null;
    if (!response.ok) throw await toError(response);
    return (await response.json()) as Session;
  })
    .then((session) => {
      setSession(session);
      return session;
    })
    .finally(() => {
      pendingRefresh = null;
    });
  return pendingRefresh;
}

function withLock<T>(run: () => Promise<T>): Promise<T> {
  // navigator.locks is missing on plain-HTTP origins other than localhost.
  return navigator.locks ? navigator.locks.request("ctip-refresh", run) : run();
}

async function toError(response: Response): Promise<ApiError> {
  const body: unknown = await response.json().catch(() => null);
  const message = (body as { error?: { message?: string } } | null)?.error?.message;
  return new ApiError(message ?? `The server answered with an error (${response.status}).`, response.status);
}

async function send(path: string, init: RequestInit = {}): Promise<Response> {
  const attempt = async () => {
    const headers = new Headers(init.headers);
    if (accessToken) headers.set("Authorization", `Bearer ${accessToken}`);
    try {
      return await fetch(BASE + path, { ...init, headers });
    } catch (error) {
      if (error instanceof DOMException && error.name === "AbortError") throw error;
      throw new ApiError("Could not reach the server. Check your connection and try again.", 0);
    }
  };

  let response = await attempt();
  if (response.status === 401 && accessToken && (await refreshSession())) {
    response = await attempt();
  }
  if (!response.ok) throw await toError(response);
  return response;
}

export async function request<T>(
  path: string,
  { method = "GET", body, signal }: { method?: string; body?: unknown; signal?: AbortSignal } = {},
): Promise<T> {
  const response = await send(path, {
    method,
    signal,
    ...(body !== undefined && {
      body: JSON.stringify(body),
      headers: { "Content-Type": "application/json" },
    }),
  });
  return (response.status === 204 ? undefined : await response.json()) as T;
}

/** Download through fetch and not a plain link, because the request needs the access token. */
export async function download(path: string, filename: string): Promise<void> {
  const url = URL.createObjectURL(await (await send(path)).blob());
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
}
