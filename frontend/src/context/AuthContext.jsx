import { createContext, useCallback, useContext, useEffect, useState } from "react";
import * as authApi from "../api/auth";
import { getStoredToken, setStoredToken, setUnauthorizedHandler } from "../api/client";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [token, setToken] = useState(() => getStoredToken());
  const [user, setUser] = useState(null);
  const [restoring, setRestoring] = useState(() => Boolean(getStoredToken()));

  const logout = useCallback(() => {
    setStoredToken(null);
    setToken(null);
    setUser(null);
  }, []);

  useEffect(() => {
    setUnauthorizedHandler(logout);
  }, [logout]);

  // Restore the session from a stored token on app load.
  useEffect(() => {
    if (!getStoredToken()) return;
    authApi
      .getMe()
      .then(setUser)
      .catch(logout)
      .finally(() => setRestoring(false));
  }, [logout]);

  const login = useCallback(async (username, password) => {
    const data = await authApi.login(username, password);
    setStoredToken(data.access_token);
    setToken(data.access_token);
    try {
      setUser(await authApi.getMe());
    } catch (err) {
      setStoredToken(null);
      setToken(null);
      throw err;
    }
  }, []);

  return (
    <AuthContext.Provider value={{ token, user, restoring, login, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}
