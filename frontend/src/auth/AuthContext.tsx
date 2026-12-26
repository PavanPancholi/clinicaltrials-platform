import { useQueryClient } from "@tanstack/react-query";
import { createContext, type ReactNode, use, useEffect, useMemo, useState } from "react";
import { refreshSession, request, setSession, subscribeToSession } from "../api/client";
import type { Role, Session, User } from "../api/types";

interface Auth {
  user: User | null;
  /** False until we know whether the visitor is logged in. */
  ready: boolean;
  logIn: (email: string, password: string) => Promise<void>;
  register: (fullName: string, email: string, password: string) => Promise<void>;
  logOut: () => Promise<void>;
}

const AuthContext = createContext<Auth | null>(null);
/** Remembers only that a session existed, so first-time visitors skip a pointless refresh. */
const HINT = "ctip-had-session";
const RANK: Record<Role, number> = { viewer: 0, researcher: 1, admin: 2 };

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const [user, setUser] = useState<User | null>(null);
  const [ready, setReady] = useState(() => !localStorage.getItem(HINT));

  useEffect(() => {
    subscribeToSession((session) => {
      setUser(session?.user ?? null);
      if (session) {
        localStorage.setItem(HINT, "1");
      } else {
        localStorage.removeItem(HINT);
        queryClient.removeQueries({ queryKey: ["private"] });
      }
    });
    if (localStorage.getItem(HINT)) {
      refreshSession()
        .catch(() => null)
        .finally(() => setReady(true));
    }
  }, [queryClient]);

  const auth = useMemo<Auth>(
    () => ({
      user,
      ready,
      logIn: async (email, password) =>
        setSession(
          await request<Session>("/auth/login", { method: "POST", body: { email, password } }),
        ),
      register: async (full_name, email, password) =>
        setSession(
          await request<Session>("/auth/register", {
            method: "POST",
            body: { full_name, email, password },
          }),
        ),
      logOut: async () => {
        await request("/auth/logout", { method: "POST" });
        setSession(null);
      },
    }),
    [user, ready],
  );
  return <AuthContext value={auth}>{children}</AuthContext>;
}

export function useAuth(): Auth {
  const auth = use(AuthContext);
  if (!auth) throw new Error("useAuth needs an AuthProvider above it");
  return auth;
}

/** Hides what a role cannot use. The API enforces the same rule; this is only for clarity. */
export function hasRole(user: User | null, minimum: Role): boolean {
  return user !== null && RANK[user.role] >= RANK[minimum];
}
