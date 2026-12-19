/** Shared UI helpers: escaping, IST formatting, SVG icons, toast, accessible modal, confirm dialog, password checklist, pagination. */
import { t } from "./i18n.js";
import { state, DEFAULT_PASSWORD_SPECIALS } from "./state.js";

export const $ = sel => document.querySelector(sel);
export const $$ = sel => [...document.querySelectorAll(sel)];
export const esc = v => String(v ?? "").replace(/[&<>"']/g, c => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
}[c]));
export const money = n => n == null ? "-" : "₹" + Number(n).toLocaleString("en-IN", { maximumFractionDigits: 0 });
export const label = s => String(s || "").replace(/_/g, " ").replace(/^./, c => c.toUpperCase()).replace(/\bId\b/g, "ID");
export const val = id => { const el = document.getElementById(id); return el ? el.value.trim() : ""; };

/** BUG-7: Format date-only YYYY-MM-DD safely in UTC (never shifts a day early), full timestamps in IST. */
export function formatDate(s) {
  if (!s) return "-";
  const str = String(s).trim();
  if (/^\d{4}-\d{2}-\d{2}$/.test(str)) {
    const [y, m, d] = str.split("-").map(Number);
    const dt = new Date(Date.UTC(y, m - 1, d));
    return dt.toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric", timeZone: "UTC" });
  }
  const dt = new Date(str);
  if (Number.isNaN(dt.getTime())) return esc(str);
  return dt.toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric", timeZone: "Asia/Kolkata" });
}

/** BUG-4: Format timestamps in IST (Asia/Kolkata). */
export function formatDateTime(s) {
  if (!s) return "-";
  const dt = new Date(String(s).trim());
  if (Number.isNaN(dt.getTime())) return esc(String(s));
  return dt.toLocaleString("en-IN", {
    day: "2-digit", month: "short", year: "numeric",
    hour: "2-digit", minute: "2-digit", hour12: true,
    timeZone: "Asia/Kolkata",
  }) + " IST";
}

/** BUG-3: Explicit action -> past participle map (never "verifyed"). */
export const DOC_ACTION_PAST = {
  verify: "verified",
  reject: "rejected",
  reopen: "re-opened",
};
export const docActionToast = action => `Document ${DOC_ACTION_PAST[action] || "updated"}`;

export const badge = (s, cls) => `<span class="badge b-${esc(String(cls || s).replace(/ /g, "_"))}">${esc(t(label(s)))}</span>`;
export const opts = (list, sel, blank) =>
  (blank ? `<option value="">${esc(blank)}</option>` : "") +
  list.map(o => `<option value="${esc(o)}" ${String(o) === String(sel ?? "") ? "selected" : ""}>${esc(o)}</option>`).join("");
export const checks = (name, list, sel = []) =>
  `<div class="chips">${list.map(o => `<label class="chk"><input type="checkbox" name="${esc(name)}" value="${esc(o)}" ${sel.includes(o) ? "checked" : ""}>${esc(label(o))}</label>`).join("")}</div>`;
export const picked = name => $$(`input[name="${name}"]:checked`).map(el => el.value);
export const field = (id, lbl, value = "", type = "text", extra = "") =>
  `<div class="field"><label for="${esc(id)}">${esc(lbl)}</label><input id="${esc(id)}" type="${esc(type)}" value="${esc(value ?? "")}" ${extra}></div>`;
export const reasonsList = arr => arr && arr.length ? `<ul class="reasons">${arr.map(x => `<li>${esc(x)}</li>`).join("")}</ul>` : "";
export const fixBox = fixes => fixes && fixes.length
  ? `<div class="fix-box"><b>What to fix:</b>${reasonsList(fixes)}</div>` : "";
export const initials = n => String(n || "?").trim().split(/\s+/).slice(0, 2).map(w => w[0]).join("").toUpperCase();

export const ICON = {
  home: '<path d="M3 11l9-8 9 8M5 10v10h14V10"/>',
  list: '<path d="M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01"/>',
  sim: '<path d="M12 2v4M12 18v4M4.93 4.93l2.83 2.83M16.24 16.24l2.83 2.83M2 12h4M18 12h4M4.93 19.07l2.83-2.83M16.24 7.76l2.83-2.83"/>',
  app: '<path d="M9 11l3 3 8-8M20 12v7a2 2 0 01-2 2H6a2 2 0 01-2-2V5a2 2 0 012-2h9"/>',
  doc: '<path d="M14 3H7a2 2 0 00-2 2v14a2 2 0 002 2h10a2 2 0 002-2V8zM14 3v5h5"/>',
  user: '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 4-6 8-6s8 2 8 6"/>',
  settings: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 00.33 1.82l.06.06a2 2 0 01-2.83 2.83l-.06-.06a1.65 1.65 0 00-1.82-.33 1.65 1.65 0 00-1 1.51V21a2 2 0 01-4 0v-.09A1.65 1.65 0 009 19.4a1.65 1.65 0 00-1.82.33l-.06.06a2 2 0 01-2.83-2.83l.06-.06a1.65 1.65 0 00.33-1.82 1.65 1.65 0 00-1.51-1H3a2 2 0 010-4h.09A1.65 1.65 0 004.6 9a1.65 1.65 0 00-.33-1.82l-.06-.06a2 2 0 012.83-2.83l.06.06a1.65 1.65 0 001.82.33H9a1.65 1.65 0 001-1.51V3a2 2 0 014 0v.09a1.65 1.65 0 001 1.51 1.65 1.65 0 001.82-.33l.06-.06a2 2 0 012.83 2.83l-.06.06a1.65 1.65 0 00-.33 1.82V9c.26.6.85 1 1.51 1H21a2 2 0 010 4h-.09a1.65 1.65 0 00-1.51 1z"/>',
  chart: '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
  check: '<path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z"/><path d="M9 12l2 2 4-4"/>',
  users: '<path d="M17 21v-2a4 4 0 00-4-4H5a4 4 0 00-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 00-3-3.87M16 3.13a4 4 0 010 7.75"/>',
  shield: '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>',
  logs: '<path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z"/><path d="M14 2v6h6M8 13h8M8 17h8M8 9h2"/>',
  bell: '<path d="M18 8a6 6 0 00-12 0c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.73 21a2 2 0 01-3.46 0"/>',
  sliders: '<path d="M4 21v-7M4 10V3M12 21v-9M12 8V3M20 21v-5M20 12V3M1 14h6M9 8h6M17 16h6"/>',
  lock: '<rect x="3" y="11" width="18" height="11" rx="2"/><path d="M7 11V7a5 5 0 0110 0v4"/>',
  eye: '<path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/>',
  star: '<path d="M12 2l3.09 6.26L22 9.27l-5 4.87 1.18 6.88L12 17.77l-6.18 3.25L7 14.14 2 9.27l6.91-1.01L12 2z"/>',
  menu: '<path d="M3 12h18M3 6h18M3 18h18"/>',
  logout: '<path d="M9 21H5a2 2 0 01-2-2V5a2 2 0 012-2h4M16 17l5-5-5-5M21 12H9"/>',
  clock: '<circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/>',
  edit: '<path d="M11 4H4a2 2 0 00-2 2v14a2 2 0 002 2h14a2 2 0 002-2v-7"/><path d="M18.5 2.5a2.121 2.121 0 013 3L12 15l-4 1 1-4 9.5-9.5z"/>',
  download: '<path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4M7 10l5 5 5-5M12 15V3"/>',
  alert: '<path d="M10.29 3.86L1.82 18a2 2 0 001.71 3h16.94a2 2 0 001.71-3L13.71 3.86a2 2 0 00-3.42 0zM12 9v4M12 17h.01"/>',
};
export const ico = n => `<svg class="ico" viewBox="0 0 24 24" aria-hidden="true">${ICON[n] || ICON.list}</svg>`;
export const logoImg = () => `<span class="logo-box"><img src="/static/logo.jpeg" width="1536" height="1024" alt="Fund MyFuture – Official Logo"></span>`;

export function bookmarkBtn(sid) {
  const saved = state.bookmarkSet.has(Number(sid));
  return `<button type="button" class="icon-btn ${saved ? "saved" : ""}" data-act="bookmark" data-id="${esc(sid)}" title="${saved ? "Remove bookmark" : "Save scholarship"}" aria-pressed="${saved}">${ico("star")}<span>${saved ? "Saved" : "Save"}</span></button>`;
}

/* ---------- toast ---------- */
let toastTimer = null;
export function toast(msg, isError = false) {
  const el = $("#toast");
  if (!el) return;
  el.textContent = msg;
  el.className = "show" + (isError ? " err" : "");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { el.className = ""; }, 3800);
}

export async function act(fn, okMsg) {
  try {
    const r = await fn();
    if (okMsg) toast(okMsg);
    return r;
  } catch (e) {
    const extra = e.data && e.data.blockers ? ": " + e.data.blockers.join("; ") : "";
    toast((e.message || "Action failed") + extra, true);
    return null;
  }
}

/* ---------- accessible modal (BUG-1: NO stopPropagation, Esc, dialog role, focus trap, return focus) ---------- */
let lastTrigger = null;
let keyHandler = null;

function focusablesIn(container) {
  return [...container.querySelectorAll(
    'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'
  )].filter(el => el.offsetParent !== null);
}

export function openModal(html, wide = false, titleText = "") {
  const root = $("#modal-root");
  if (!lastTrigger && document.activeElement instanceof HTMLElement) {
    lastTrigger = document.activeElement;
  }
  root.innerHTML = `<div class="overlay" data-act="closemodal">
    <div class="modal${wide ? " wide" : ""}" role="dialog" aria-modal="true" ${titleText ? `aria-label="${esc(titleText)}"` : 'aria-labelledby="modal-title"'}>
      ${html}
    </div>
  </div>`;

  const modal = root.querySelector(".modal");
  const focusables = focusablesIn(modal);
  if (focusables.length) focusables[0].focus();

  if (keyHandler) document.removeEventListener("keydown", keyHandler);
  keyHandler = e => {
    if (e.key === "Escape") {
      e.preventDefault();
      closeModal();
      return;
    }
    if (e.key === "Tab") {
      const els = focusablesIn(modal);
      if (!els.length) return;
      const first = els[0];
      const last = els[els.length - 1];
      if (e.shiftKey && document.activeElement === first) {
        e.preventDefault();
        last.focus();
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault();
        first.focus();
      }
    }
  };
  document.addEventListener("keydown", keyHandler);
}

export function closeModal() {
  const root = $("#modal-root");
  if (root) root.innerHTML = "";
  if (keyHandler) {
    document.removeEventListener("keydown", keyHandler);
    keyHandler = null;
  }
  if (lastTrigger && typeof lastTrigger.focus === "function") {
    try { lastTrigger.focus(); } catch {}
  }
  lastTrigger = null;
}

/* ---------- in-app confirm dialog (replaces native confirm()) ---------- */
export function confirmDialog(message, { title = "Please confirm", confirmLabel = "Confirm", danger = false } = {}) {
  return new Promise(resolve => {
    openModal(`
      <div class="spread">
        <h2 id="modal-title">${esc(title)}</h2>
        <button type="button" class="btn sm" id="cfm_close">${esc(t("Close"))}</button>
      </div>
      <p class="cfm-msg">${esc(message)}</p>
      <div class="row mt-md">
        <button type="button" class="btn ${danger ? "bad" : "p"}" id="cfm_ok">${esc(confirmLabel)}</button>
        <button type="button" class="btn" id="cfm_cancel">${esc(t("Cancel"))}</button>
      </div>
    `, false, title);

    const finish = ok => {
      closeModal();
      resolve(ok);
    };
    const okBtn = $("#cfm_ok");
    const cancelBtn = $("#cfm_cancel");
    const closeBtn = $("#cfm_close");
    if (okBtn) okBtn.addEventListener("click", () => finish(true));
    if (cancelBtn) cancelBtn.addEventListener("click", () => finish(false));
    if (closeBtn) closeBtn.addEventListener("click", () => finish(false));
  });
}

/* ---------- password input with show/hide toggle & live checklist (Phase 4) ---------- */
export function passwordFieldHtml(id, lbl, { showChecklist = false, autocomplete = "new-password" } = {}) {
  const specials = (state.user && state.user.password_specials) || DEFAULT_PASSWORD_SPECIALS;
  const checklist = showChecklist ? `
    <ul class="pw-checklist" id="${esc(id)}_rules" aria-live="polite">
      <li data-rule="len">8–128 characters</li>
      <li data-rule="upper">One uppercase letter (A–Z)</li>
      <li data-rule="lower">One lowercase letter (a–z)</li>
      <li data-rule="digit">One number (0–9)</li>
      <li data-rule="special">One special character (${esc(specials)})</li>
    </ul>` : "";
  return `<div class="field">
    <label for="${esc(id)}">${esc(lbl)}</label>
    <div class="pw-wrap">
      <input id="${esc(id)}" type="password" autocomplete="${esc(autocomplete)}">
      <button type="button" class="pw-toggle" data-toggle-pw="${esc(id)}" aria-label="Show password" title="Show or hide password">${ico("eye")}</button>
    </div>
    ${checklist}
  </div>`;
}

export function checkPasswordRules(pw) {
  const specials = (state.user && state.user.password_specials) || DEFAULT_PASSWORD_SPECIALS;
  return {
    len: pw.length >= 8 && pw.length <= 128,
    upper: /[A-Z]/.test(pw),
    lower: /[a-z]/.test(pw),
    digit: /\d/.test(pw),
    special: [...pw].some(ch => specials.includes(ch)),
  };
}

export function bindPasswordChecklist(inputId) {
  const input = document.getElementById(inputId);
  const rulesEl = document.getElementById(inputId + "_rules");
  if (!input || !rulesEl) return;
  const update = () => {
    const res = checkPasswordRules(input.value);
    for (const [k, ok] of Object.entries(res)) {
      const li = rulesEl.querySelector(`[data-rule="${k}"]`);
      if (li) li.classList.toggle("ok", ok);
    }
  };
  input.addEventListener("input", update);
  update();
}

/* ---------- pagination, loading skeletons, error state ---------- */
export function paginationBar({ page, total_pages, total, actName }) {
  if (!total_pages || total_pages <= 1) {
    return total != null ? `<div class="pag-bar"><span class="muted">${total} record${total === 1 ? "" : "s"}</span></div>` : "";
  }
  return `<div class="pag-bar">
    <span class="muted">Page <b>${page}</b> of <b>${total_pages}</b> (${total} total)</span>
    <div class="row">
      <button type="button" class="btn sm" data-act="${esc(actName)}" data-id="${page - 1}" ${page <= 1 ? "disabled" : ""}>${esc(t("Previous"))}</button>
      <button type="button" class="btn sm" data-act="${esc(actName)}" data-id="${page + 1}" ${page >= total_pages ? "disabled" : ""}>${esc(t("Next"))}</button>
    </div>
  </div>`;
}

export function renderPreviewBody(url, filename, mimeType) {
  const isPdf = (mimeType && mimeType.includes("pdf")) || (filename || "").toLowerCase().endsWith(".pdf");
  if (isPdf) return `<iframe class="preview-frame" title="${esc(filename)}" src="${esc(url)}"></iframe>`;
  return `<img class="preview-img" src="${esc(url)}" alt="${esc(filename)}">`;
}

export function errorCard(message) {
  return `<div class="card alert a-bad">
    <div class="spread"><span>${esc(message)}</span><button type="button" class="btn sm" data-act="retryroute">${esc(t("Retry"))}</button></div>
  </div>`;
}

export function skeletonCard() {
  return `<div class="card skeleton-card" aria-busy="true" aria-label="Loading">
    <div class="skel skel-lg"></div>
    <div class="skel skel-md"></div>
    <div class="skel skel-sm"></div>
  </div>`;
}

export function formatBytes(bytes) {
  if (!bytes && bytes !== 0) return "";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function setProgressWidths(root = document) {
  root.querySelectorAll("[data-width]").forEach(el => {
    const w = Math.max(0, Math.min(100, Number(el.dataset.width) || 0));
    el.style.width = `${w}%`;
  });
  root.querySelectorAll("[data-ring]").forEach(el => {
    const p = Math.max(0, Math.min(100, Number(el.dataset.ring) || 0));
    el.style.setProperty("--p", String(p));
  });
}
