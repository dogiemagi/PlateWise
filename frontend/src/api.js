// In production set VITE_API_URL (e.g. https://platewise-api.onrender.com). In dev the Vite proxy handles /api.
const BASE = (import.meta.env.VITE_API_URL || "").replace(/\/$/, "");

export const getToken = () => {
  try { return localStorage.getItem("pw_token"); } catch { return null; }
};
export const setToken = (t) => {
  try { t ? localStorage.setItem("pw_token", t) : localStorage.removeItem("pw_token"); } catch { /* storage blocked */ }
};

async function request(path, { method = "GET", body, params } = {}) {
  const qs = params ? "?" + new URLSearchParams(Object.entries(params).filter(([, v]) => v !== "" && v != null)) : "";
  const token = getToken();
  let res;
  try {
    res = await fetch(BASE + path + qs, {
      method,
      headers: { ...(body ? { "Content-Type": "application/json" } : {}), ...(token ? { Authorization: "Bearer " + token } : {}) },
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch {
    // fetch only rejects when the network/CORS layer fails (server asleep, offline, blocked)
    throw new Error("Can't reach the server. Check your connection, or wait a few seconds if it was idle, and try again.");
  }
  if (res.status === 401 && token) window.dispatchEvent(new Event("pw-logout"));
  if (!res.ok) {
    let msg = res.statusText;
    try {
      const j = await res.json();
      msg = typeof j.detail === "string" ? j.detail : Array.isArray(j.detail) ? j.detail.map((d) => d.msg).join("; ") : msg;
      if (j.request_id) msg += ` (ref ${j.request_id})`; // quote this to support / find it in the logs
    } catch { /* non-JSON error */ }
    throw new Error(msg || "Request failed");
  }
  return res;
}

export async function api(path, opts) {
  const res = await request(path, opts);
  return res.status === 204 ? null : res.json();
}

/** Downloads a JSON export of everything stored about the signed-in user. */
export async function downloadExport() {
  const res = await request("/api/export");
  const url = URL.createObjectURL(await res.blob());
  const a = document.createElement("a");
  a.href = url;
  a.download = "platewise-data.json";
  a.click();
  URL.revokeObjectURL(url);
}

// Browser crashes are sent to the API so they show up in the same logs/Sentry as server errors. Capped per page load.
let reported = 0;
export function reportError(message, stack) {
  if (reported++ >= 5) return;
  try {
    fetch(BASE + "/api/client-error", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: String(message).slice(0, 500), stack: String(stack || "").slice(0, 4000), url: location.pathname }),
      keepalive: true,
    }).catch(() => {});
  } catch { /* never let reporting throw */ }
}
