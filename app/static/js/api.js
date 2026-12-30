/**
 * Shared REST API client for AutoFlow.
 * Automatically includes the Flask-WTF CSRF token on state-changing requests.
 */
window.AutoFlowAPI = (() => {
  const BASE_URL = "/api/v1";

  function getCsrfToken() {
    const meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute("content") : "";
  }

  async function request(path, options = {}) {
    const method = (options.method || "GET").toUpperCase();
    const headers = new Headers(options.headers || {});
    headers.set("Accept", "application/json");

    if (options.body && !headers.has("Content-Type")) {
      headers.set("Content-Type", "application/json");
    }

    if (!["GET", "HEAD", "OPTIONS", "TRACE"].includes(method)) {
      const token = getCsrfToken();
      if (token) {
        headers.set("X-CSRFToken", token);
      }
    }

    const response = await fetch(`${BASE_URL}${path}`, {
      ...options,
      method,
      headers,
      credentials: "same-origin",
    });

    const payload = await response.json().catch(() => ({
      success: false,
      error: { code: "INVALID_RESPONSE", message: "Server returned non-JSON response." },
    }));

    if (!response.ok || payload.success === false) {
      const err = new Error(payload?.error?.message || `Request failed (${response.status})`);
      err.code = payload?.error?.code || "HTTP_ERROR";
      err.status = response.status;
      err.details = payload?.error?.details || null;
      throw err;
    }

    return payload;
  }

  return {
    get: (path) => request(path, { method: "GET" }),
    post: (path, body) => request(path, { method: "POST", body: JSON.stringify(body) }),
    put: (path, body) => request(path, { method: "PUT", body: JSON.stringify(body) }),
    patch: (path, body) => request(path, { method: "PATCH", body: JSON.stringify(body) }),
    delete: (path) => request(path, { method: "DELETE" }),
  };
})();
