import type { Session } from "./types";
import { ApiError, request, setSession } from "./client";

const session = (token: string): Session => ({
  access_token: token,
  user: { id: "1", email: "a@example.com", full_name: "A", role: "viewer", is_active: true, created_at: "" },
});
const json = (status: number, body: unknown) => new Response(JSON.stringify(body), { status });

afterEach(() => {
  vi.unstubAllGlobals();
  setSession(null);
});

it("refreshes an expired token once, even for simultaneous requests", async () => {
  const calls: string[] = [];
  vi.stubGlobal("fetch", async (path: string, init: RequestInit) => {
    calls.push(path);
    if (path.endsWith("/auth/refresh")) return json(200, session("new"));
    const token = new Headers(init.headers).get("Authorization");
    return token === "Bearer new" ? json(200, { ok: true }) : json(401, {});
  });
  setSession(session("old"));

  const results = await Promise.all([request("/a"), request("/b")]);

  expect(results).toEqual([{ ok: true }, { ok: true }]);
  expect(calls.filter((c) => c.endsWith("/refresh"))).toHaveLength(1);
});

it("does not try to refresh for visitors without a session", async () => {
  const fetch = vi.fn(async () => json(401, { error: { message: "Log in to do this." } }));
  vi.stubGlobal("fetch", fetch);
  await expect(request("/a")).rejects.toThrow("Log in to do this.");
  expect(fetch).toHaveBeenCalledTimes(1);
});

it("explains a lost connection", async () => {
  vi.stubGlobal("fetch", async () => {
    throw new TypeError("Failed to fetch");
  });
  await expect(request("/a")).rejects.toEqual(
    new ApiError("Could not reach the server. Check your connection and try again.", 0),
  );
});
