import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import { csrf, me, signIn, signOut, type Role, type UserInfo } from '../api/auth';

type AuthContextValue = {
  user: UserInfo | null; loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  refresh: () => Promise<void>;
  hasRole: (...roles: Role[]) => boolean;
};
const AuthContext = createContext<AuthContextValue | null>(null);
export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserInfo | null>(null);
  const [loading, setLoading] = useState(true);
  async function refresh() {
    try { setUser(await me()); } catch { setUser(null); }
  }
  useEffect(() => { let cancelled = false; me().then((data) => { if (!cancelled) setUser(data); }).catch(() => { if (!cancelled) setUser(null); }).finally(() => { if (!cancelled) setLoading(false); }); return () => { cancelled = true; }; }, []);
  async function login(email: string, password: string) { await csrf(); setUser(await signIn(email, password)); }
  async function logout() { await csrf(); await signOut(); setUser(null); }
  const value = useMemo(() => ({ user, loading, login, logout, refresh,
    hasRole: (...roles: Role[]) => Boolean(user?.roles.some((role) => roles.includes(role))),
  }), [user, loading]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
export function useAuth() { const value = useContext(AuthContext); if (!value) throw new Error('Missing AuthProvider'); return value; }
