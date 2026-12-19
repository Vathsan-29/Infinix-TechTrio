/** Fetch wrapper with JSON handling, credential cookies, and 401 redirect. */
import { state } from "./state.js";

export async function api(method, url, body, form) {
  const opts = { method, credentials: "same-origin", headers: {} };
  if (form) {
    opts.body = form;
  } else if (body !== undefined) {
    opts.headers["Content-Type"] = "application/json";
    opts.body = JSON.stringify(body);
  }
  let res;
  try {
    res = await fetch(url, opts);
  } catch {
    const err = new Error("Cannot reach the server. Please check your connection and try again.");
    err.status = 0;
    throw err;
  }
  let data = {};
  try {
    data = await res.json();
  } catch {
    data = { error: res.ok ? "" : `Server returned ${res.status} ${res.statusText || ""}`.trim() };
  }
  if (res.status === 401 && state.user && !url.includes("/change-password") && !url.includes("/login")) {
    state.user = null;
    location.hash = "#/login";
  }
  if (!res.ok) {
    const err = new Error(data.error || "Request failed");
    err.data = data;
    err.status = res.status;
    throw err;
  }
  return data;
}

export const get = url => api("GET", url);
export const post = (url, body) => api("POST", url, body ?? {});
export const put = (url, body) => api("PUT", url, body);
export const del = url => api("DELETE", url);
