/* frontend/src/contexts/AuthContext.tsx — Auth state management */
import { createContext, useContext, useState, useCallback, useEffect, type ReactNode } from 'react';
import { BRAND } from '../config/brand';
import { ROLE_PERMISSIONS } from '../config/permissions';
import { buildApiUrl } from '../services/api';

export interface AuthUser {
  id: number;
  username: string;
  role: string;
}

export interface GoogleAuthResult {
  status: 'active' | 'pending';
  message?: string;
}

interface AuthState {
  user: AuthUser | null;
  token: string | null;
  isAuthenticated: boolean;
  login: (username: string, password: string, rememberMe?: boolean) => Promise<void>;
  demoLogin: (username: string, rememberMe?: boolean) => Promise<void>;
  googleLogin: (credential: string, rememberMe?: boolean) => Promise<GoogleAuthResult>;
  logout: () => void;
  hasPermission: (perm: string) => boolean;
}

const AuthContext = createContext<AuthState | null>(null);

function readStoredSession(): { token: string | null; user: AuthUser | null } {
  const token =
    localStorage.getItem(BRAND.storageTokenKey) ??
    sessionStorage.getItem(BRAND.storageTokenKey);
  const rawUser =
    localStorage.getItem(BRAND.storageUserKey) ??
    sessionStorage.getItem(BRAND.storageUserKey);

  if (!token || !rawUser) return { token: null, user: null };
  try {
    return { token, user: JSON.parse(rawUser) as AuthUser };
  } catch {
    return { token: null, user: null };
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [{ token, user }, setSession] = useState<{ token: string | null; user: AuthUser | null }>(
    () => readStoredSession(),
  );

  const authenticate = useCallback(
    async (endpoint: string, payload: Record<string, unknown>, rememberMe: boolean) => {
      let res: Response;
      try {
        res = await fetch(buildApiUrl(endpoint), {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        });
      } catch {
        throw new Error('Unable to reach server. Check your connection and try again.');
      }

      if (!res.ok) {
        if (res.status === 401) {
          throw new Error('Invalid username or password');
        }
        if (res.status === 429) {
          throw new Error('Too many attempts. Try again later.');
        }
        if (res.status === 403) {
          const errBody = await res.json().catch(() => null);
          throw new Error(errBody?.detail ?? 'Access denied.');
        }
        throw new Error('Sign-in failed. Please try again.');
      }

      const data = await res.json();
      const targetStorage = rememberMe ? localStorage : sessionStorage;
      const otherStorage = rememberMe ? sessionStorage : localStorage;

      otherStorage.removeItem(BRAND.storageTokenKey);
      otherStorage.removeItem(BRAND.storageUserKey);
      targetStorage.setItem(BRAND.storageTokenKey, data.access_token);
      targetStorage.setItem(BRAND.storageUserKey, JSON.stringify(data.user));
      setSession({ token: data.access_token, user: data.user });
    },
    [],
  );

  const login = useCallback(
    async (username: string, password: string, rememberMe = false) =>
      authenticate('/api/auth/login', { username, password, remember_me: rememberMe }, rememberMe),
    [authenticate],
  );

  const demoLogin = useCallback(
    async (username: string, rememberMe = false) =>
      authenticate('/api/auth/demo-login', { username, remember_me: rememberMe }, rememberMe),
    [authenticate],
  );

  const googleLogin = useCallback(
    async (credential: string, rememberMe = false): Promise<GoogleAuthResult> => {
      let res: Response;
      try {
        res = await fetch(buildApiUrl('/api/auth/google'), {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ credential, remember_me: rememberMe }),
        });
      } catch {
        throw new Error('Unable to reach server. Check your connection and try again.');
      }

      if (res.status === 202) {
        const body = await res.json().catch(() => null);
        return {
          status: 'pending',
          message: body?.message ?? 'Your account is awaiting admin approval.',
        };
      }

      if (!res.ok) {
        const errBody = await res.json().catch(() => null);
        if (res.status === 401) {
          throw new Error(errBody?.detail ?? 'Invalid Google credential');
        }
        if (res.status === 429) {
          throw new Error('Too many attempts. Try again later.');
        }
        if (res.status === 403 || res.status === 503) {
          throw new Error(errBody?.detail ?? 'Access denied.');
        }
        throw new Error('Google sign-in failed. Please try again.');
      }

      const data = await res.json();
      const targetStorage = rememberMe ? localStorage : sessionStorage;
      const otherStorage = rememberMe ? sessionStorage : localStorage;

      otherStorage.removeItem(BRAND.storageTokenKey);
      otherStorage.removeItem(BRAND.storageUserKey);
      targetStorage.setItem(BRAND.storageTokenKey, data.access_token);
      targetStorage.setItem(BRAND.storageUserKey, JSON.stringify(data.user));
      setSession({ token: data.access_token, user: data.user });
      return { status: 'active' };
    },
    [],
  );

  const logout = useCallback(() => {
    localStorage.removeItem(BRAND.storageTokenKey);
    localStorage.removeItem(BRAND.storageUserKey);
    sessionStorage.removeItem(BRAND.storageTokenKey);
    sessionStorage.removeItem(BRAND.storageUserKey);
    setSession({ token: null, user: null });
  }, []);

  const hasPermission = useCallback(
    (perm: string) => {
      if (!user) return false;
      const perms = ROLE_PERMISSIONS[user.role];
      return perms ? perms.has(perm) : false;
    },
    [user],
  );

  // Listen for 401 from anywhere (token expired)
  useEffect(() => {
    const handler = () => logout();
    window.addEventListener('auth:logout', handler);
    return () => window.removeEventListener('auth:logout', handler);
  }, [logout]);

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        isAuthenticated: !!token && !!user,
        login,
        demoLogin,
        googleLogin,
        logout,
        hasPermission,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used within AuthProvider');
  return ctx;
}
