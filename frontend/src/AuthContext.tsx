import { createContext, useContext, useState, useEffect, ReactNode } from 'react';
import { AuthUser, authGetMe, authLogin, authLogout } from './api';

interface AuthContextType {
  user: AuthUser | null;
  loading: boolean;
  login: (loginStr: string, password: string) => Promise<string | null>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    authGetMe()
      .then(setUser)
      .catch(() => setUser(null))
      .finally(() => setLoading(false));
  }, []);

  const login = async (loginStr: string, password: string): Promise<string | null> => {
    try {
      const u = await authLogin(loginStr, password);
      setUser(u);
      return null;
    } catch (err: any) {
      return err.response?.data?.detail || 'Error de conexión';
    }
  };

  const logout = async () => {
    await authLogout();
    setUser(null);
  };

  return (
    <AuthContext.Provider value={{ user, loading, login, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used within AuthProvider');
  return ctx;
}
