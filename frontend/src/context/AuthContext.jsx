import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { apiClient, getStoredToken, setStoredToken } from "../api/client";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [virtualAccount, setVirtualAccount] = useState(null);
  const [planCode, setPlanCode] = useState("FREE");
  const [loading, setLoading] = useState(true);

  const loadProfile = useCallback(async () => {
    const token = getStoredToken();
    if (!token) {
      setUser(null);
      setVirtualAccount(null);
      setLoading(false);
      return;
    }
    try {
      const res = await apiClient.get("/api/v1/users/me");
      setUser(res.data.user);
      setVirtualAccount(res.data.virtual_account);
      setPlanCode(res.data.subscription_plan_code || "FREE");
    } catch {
      setStoredToken(null);
      setUser(null);
      setVirtualAccount(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadProfile();
    const onExpired = () => {
      setStoredToken(null);
      setUser(null);
      setVirtualAccount(null);
    };
    window.addEventListener("invexia:auth-expired", onExpired);
    return () => window.removeEventListener("invexia:auth-expired", onExpired);
  }, [loadProfile]);

  const login = async (email, password) => {
    const res = await apiClient.post("/api/v1/auth/login", { email, password });
    setStoredToken(res.data.access_token);
    await loadProfile();
    return res.data;
  };

  const register = async (fullName, email, password) => {
    const res = await apiClient.post("/api/v1/auth/register", {
      full_name: fullName,
      email,
      password,
    });
    setStoredToken(res.data.access_token);
    await loadProfile();
    return res.data;
  };

  const logout = async () => {
    try {
      await apiClient.post("/api/v1/auth/logout");
    } catch {
      // ignore network error on logout
    } finally {
      setStoredToken(null);
      setUser(null);
      setVirtualAccount(null);
    }
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        virtualAccount,
        planCode,
        loading,
        login,
        register,
        logout,
        refreshProfile: loadProfile,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}

