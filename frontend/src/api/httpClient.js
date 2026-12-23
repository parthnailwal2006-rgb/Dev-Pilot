const API_BASE = (import.meta.env.VITE_API_BASE_URL || "http://localhost:8000").replace(/\/$/, "");

export function getApiBaseUrl() {
  return API_BASE;
}

export function getWsBaseUrl() {
  return (import.meta.env.VITE_WS_BASE_URL || "ws://localhost:8000").replace(/\/$/, "");
}

export function getLoginUrl() {
  return `${API_BASE}/api/auth/login`;
}

export async function apiRequest(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    },
  });

  if (response.status === 204) {
    return null;
  }

  let data = null;
  const contentType = response.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    try {
      data = await response.json();
    } catch {
      data = null;
    }
  }

  if (!response.ok) {
    const err = new Error(
      data?.error?.message || data?.detail || `Request failed with status ${response.status}`
    );
    err.status = response.status;
    err.code = data?.error?.code || "HTTP_ERROR";
    err.details = data?.error?.details || null;
    throw err;
  }

  return data;
}
