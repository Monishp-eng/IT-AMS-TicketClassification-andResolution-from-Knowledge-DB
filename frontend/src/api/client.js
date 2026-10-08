import axios from "axios";

const TOKEN_KEY = "tra_token";

const defaultApiUrl =
  typeof window !== "undefined" &&
  window.location.hostname !== "localhost" &&
  window.location.hostname !== "127.0.0.1"
    ? "https://it-ams-ticketclassification.onrender.com/api"
    : "http://localhost:8000/api";

export const API_URL = import.meta.env.VITE_API_URL || defaultApiUrl;

// localStorage can throw (private mode, blocked storage) — never let it break the app.
export function getStoredToken() {
  try {
    return localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setStoredToken(token) {
  try {
    if (token) localStorage.setItem(TOKEN_KEY, token);
    else localStorage.removeItem(TOKEN_KEY);
  } catch {
    /* ignore */
  }
}

// AuthContext registers its logout here so a 401 anywhere returns to the login page.
let onUnauthorized = () => {};
export function setUnauthorizedHandler(fn) {
  onUnauthorized = fn;
}

const client = axios.create({ baseURL: API_URL });

client.interceptors.request.use((config) => {
  const token = getStoredToken();
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

client.interceptors.response.use(
  (response) => response,
  (error) => {
    const isLogin = error.config?.url?.endsWith("/auth/login");
    if (error.response?.status === 401 && !isLogin) onUnauthorized();
    return Promise.reject(error);
  }
);

/** Readable message from an axios error (FastAPI returns {detail}). */
export function errorMessage(error) {
  const detail = error?.response?.data?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) return detail.map((d) => d.msg).join(", ");
  return error?.message || "Something went wrong";
}

export default client;
