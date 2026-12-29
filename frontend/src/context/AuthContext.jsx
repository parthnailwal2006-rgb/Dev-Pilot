import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { apiRequest } from "../api/httpClient";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [githubAuthExpired, setGithubAuthExpired] = useState(false);
  const requestIdRef = useRef(0);

  useEffect(() => {
    const handleGithubUnauthorized = () => setGithubAuthExpired(true);
    window.addEventListener("devpilot:github-unauthorized", handleGithubUnauthorized);
    return () => {
      window.removeEventListener("devpilot:github-unauthorized", handleGithubUnauthorized);
    };
  }, []);

  const refreshUser = useCallback(async () => {
    const reqId = ++requestIdRef.current;
    setLoading(true);
    setError(null);
    setGithubAuthExpired(false);
    try {
      const me = await apiRequest("/api/auth/me");
      if (reqId === requestIdRef.current) setUser(me);
    } catch (err) {
      if (reqId === requestIdRef.current) {
        if (err.status !== 401) {
          setError(err.message);
        }
        setUser(null);
      }
    } finally {
      if (reqId === requestIdRef.current) setLoading(false);
    }
  }, []);

  useEffect(() => {
    const reqId = ++requestIdRef.current;
    (async () => {
      try {
        const me = await apiRequest("/api/auth/me");
        if (reqId === requestIdRef.current) setUser(me);
      } catch (err) {
        if (reqId === requestIdRef.current) {
          if (err.status !== 401) setError(err.message);
          setUser(null);
        }
      } finally {
        if (reqId === requestIdRef.current) setLoading(false);
      }
    })();
    return () => {
      requestIdRef.current += 1;
    };
  }, []);

  const logout = useCallback(async () => {
    requestIdRef.current += 1;
    try {
      await apiRequest("/api/auth/logout", { method: "POST" });
    } finally {
      requestIdRef.current += 1;
      setUser(null);
      setGithubAuthExpired(false);
    }
  }, []);

  return (
    <AuthContext.Provider
      value={{
        user,
        isAuthenticated: Boolean(user),
        loading,
        error,
        githubAuthExpired,
        logout,
        refreshUser,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside <AuthProvider>");
  }
  return ctx;
}
