import axios from "axios";

const defaultWsBase =
  typeof window !== "undefined"
    ? `${window.location.protocol === "https:" ? "wss:" : "ws:"}//${
        window.location.host
      }`
    : "ws://127.0.0.1:8000";

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL !== undefined &&
  import.meta.env.VITE_API_BASE_URL !== ""
    ? import.meta.env.VITE_API_BASE_URL
    : "";

export const WS_BASE_URL =
  import.meta.env.VITE_WS_BASE_URL !== undefined &&
  import.meta.env.VITE_WS_BASE_URL !== ""
    ? import.meta.env.VITE_WS_BASE_URL
    : defaultWsBase;

const TOKEN_STORAGE_KEY = "invexia_access_token";

export function extractApiError(err, fallback = "Request failed.") {
  const detail = err?.response?.data?.detail;
  if (typeof detail === "string" && detail.trim()) return detail;
  if (Array.isArray(detail) && detail.length > 0) {
    return detail.map((item) => item?.msg || JSON.stringify(item)).join("; ");
  }
  if (detail && typeof detail === "object" && detail.message) {
    return String(detail.message);
  }
  if (err?.message) return err.message;
  return fallback;
}

export function getStoredToken() {
  return localStorage.getItem(TOKEN_STORAGE_KEY);
}

export function setStoredToken(token) {
  if (token) {
    localStorage.setItem(TOKEN_STORAGE_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_STORAGE_KEY);
  }
}

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  withCredentials: true,
  headers: {
    "Content-Type": "application/json",
  },
});

apiClient.interceptors.request.use((config) => {
  const token = getStoredToken();
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

let refreshPromise = null;

apiClient.interceptors.response.use(
  (response) => response,
  async (error) => {
    const original = error.config;
    if (
      error.response?.status === 401 &&
      !original._retry &&
      !original.url?.includes("/api/v1/auth/login") &&
      !original.url?.includes("/api/v1/auth/register") &&
      !original.url?.includes("/api/v1/auth/refresh")
    ) {
      original._retry = true;
      try {
        if (!refreshPromise) {
          refreshPromise = axios
            .post(
              `${API_BASE_URL}/api/v1/auth/refresh`,
              {},
              { withCredentials: true }
            )
            .finally(() => {
              refreshPromise = null;
            });
        }
        const res = await refreshPromise;
        const newToken = res.data.access_token;
        setStoredToken(newToken);
        original.headers.Authorization = `Bearer ${newToken}`;
        return apiClient(original);
      } catch (refreshErr) {
        setStoredToken(null);
        if (typeof window !== "undefined") {
          window.dispatchEvent(new Event("invexia:auth-expired"));
        }
        return Promise.reject(refreshErr);
      }
    }
    return Promise.reject(error);
  }
);
