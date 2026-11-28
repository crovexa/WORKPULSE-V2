import { createContext, useContext, useEffect, useState, ReactNode } from "react";
import { api, getToken, login as doLogin, logout as doLogout, setToken } from "./api";

type Role = "holder" | "hr" | "employee" | "";
interface Me {
  user_id: number;
  email: string;
  role: Role;
  organization_id: number | null;
  name: string;
  mfa_enabled: boolean;
}
interface AuthCtx {
  me: Me | null;
  loading: boolean;
  login: (email: string, password: string, code?: string) => Promise<void>;
  logout: () => void;
}
const Ctx = createContext<AuthCtx>({} as AuthCtx);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [me, setMe] = useState<Me | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!getToken()) {
      setLoading(false);
      return;
    }
    api<Me>("/api/auth/me")
      .then(setMe)
      .catch(() => setToken(null))
      .finally(() => setLoading(false));
  }, []);

  const login = async (email: string, password: string, code = "") => {
    await doLogin(email, password, code);
    setMe(await api<Me>("/api/auth/me"));
  };
  const logout = () => {
    doLogout();
    setMe(null);
  };

  return <Ctx.Provider value={{ me, loading, login, logout }}>{children}</Ctx.Provider>;
}

export const useAuth = () => useContext(Ctx);