import { createContext, useContext, useEffect, useState, ReactNode } from "react";
import { api, tokenStore } from "./api";
import type { CurrentUser } from "./types";

interface AuthCtx {
  user: CurrentUser | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  logout: () => void;
}

const Ctx = createContext<AuthCtx>(null as unknown as AuthCtx);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<CurrentUser | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!tokenStore.access) {
      setLoading(false);
      return;
    }
    api
      .get<CurrentUser>("/auth/me")
      .then((r) => setUser(r.data))
      .catch(() => tokenStore.clear())
      .finally(() => setLoading(false));
  }, []);

  async function login(email: string, password: string) {
    const resp = await api.post("/auth/login", { email, password });
    tokenStore.set(resp.data.access_token, resp.data.refresh_token);
    const me = await api.get<CurrentUser>("/auth/me");
    setUser(me.data);
  }

  function logout() {
    const refresh = tokenStore.refresh;
    if (refresh) api.post("/auth/logout", { refresh_token: refresh }).catch(() => {});
    tokenStore.clear();
    setUser(null);
  }

  return <Ctx.Provider value={{ user, loading, login, logout }}>{children}</Ctx.Provider>;
}

export const useAuth = () => useContext(Ctx);
