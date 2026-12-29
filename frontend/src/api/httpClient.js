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

function formatErrorDetail(detail) {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail
      .map((item) => (typeof item === "string" ? item : item?.msg || String(item)))
      .filter(Boolean)
      .join("; ");
  }
  return "";
}

export function isSafeHttpUrl(rawUrl) {
  if (typeof rawUrl !== "string" || !rawUrl.trim()) return false;
  try {
    const parsed = new URL(rawUrl);
    return parsed.protocol === "https:" || parsed.protocol === "http:";
  } catch {
    return false;
  }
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
      if (response.ok) {
        const err = new Error("Invalid JSON response from server.");
        err.status = response.status;
        err.code = "INVALID_JSON";
        throw err;
      }
      data = null;
    }
  } else if (response.ok) {
    const err = new Error(`Unexpected response content-type: ${contentType || "unknown"}`);
    err.status = response.status;
    err.code = "INVALID_CONTENT_TYPE";
    throw err;
  }

  if (!response.ok) {
    const formattedDetail = formatErrorDetail(data?.detail);
    const err = new Error(
      data?.error?.message || formattedDetail || `Request failed with status ${response.status}`
    );
    err.status = response.status;
    err.code = data?.error?.code || "HTTP_ERROR";
    err.details = data?.error?.details || null;
    if (err.code === "GITHUB_UNAUTHORIZED" && typeof window !== "undefined") {
      window.dispatchEvent(new CustomEvent("devpilot:github-unauthorized"));
    }
    throw err;
  }

  return data;
}
