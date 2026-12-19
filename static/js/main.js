/** Fund MyFuture SPA entry point: fixed topbar, student notification bell dropdown (R8),
 *  avatar menu, SVG sidebar, hash router, and delegated actions (zero inline handlers). */
import { get, post, del } from "./api.js";
import { t, toggleLang } from "./i18n.js";
import { state } from "./state.js";
import { $, esc, formatDateTime, ico, initials, logoImg, toast, act, closeModal, confirmDialog, errorCard, skeletonCard } from "./ui.js";
import { loadUser, renderAuthPage, openChangePasswordModal } from "./pages/auth.js";
import { renderHome } from "./pages/student/home.js";
import { renderScholarships, renderScholarshipDetail } from "./pages/student/scholarships.js";
import { renderWhatIf } from "./pages/student/whatif.js";
import { renderApplications, openTrackAppModal } from "./pages/student/applications.js";
import { renderDocuments, openOwnDocPreview, deleteOwnDoc } from "./pages/student/documents.js";
import { renderProfile } from "./pages/student/profile.js";
import { renderSettings } from "./pages/student/settings.js";
import { renderAdminDashboard } from "./pages/admin/dashboard.js";
import { renderAdminScholarships, openScholarshipFormModal, deleteAdminScholarship } from "./pages/admin/scholarships.js";
import { renderAdminDocs, openAdminDocPreview, openRejectDocModal } from "./pages/admin/documents.js";
import { renderAdminApps, openAdminAppDetail } from "./pages/admin/applications.js";
import { renderAdminStudents, openStudentDetailModal } from "./pages/admin/students.js";
import { renderAdminAdmins } from "./pages/admin/admins.js";
import { renderAdminLogs } from "./pages/admin/logs.js";
import { renderAdminProfileRequests } from "./pages/admin/profile_requests.js";
import { renderAdminProfileFields } from "./pages/admin/profile_fields.js";

const BRAND = "Fund MyFuture";
const TAGLINE = "From Financial Hurdles to Future Builders.";
let openDropdown = null; // "notif" | "avatar" | null
let mobileNavOpen = false;

async function refreshMeta() {
  if (!state.user) return;
  try {
    if (state.user.role === "student") {
      const [n, b] = await Promise.all([get("/api/notifications"), get("/api/bookmarks")]);
      state.unreadNotifs = n.unread_count || 0;
      state.notifList = n.notifications || [];
      state.bookmarkSet = new Set(b.map(x => Number(x.scholarship_id)));
      updateBellBadge();
    } else {
      state.unreadNotifs = 0;
      state.notifList = [];
      state.bookmarkSet = new Set();
    }
  } catch {}
}

function updateBellBadge() {
  const b = $("#bell_badge");
  if (!b) return;
  if (state.unreadNotifs > 0) {
    b.textContent = String(state.unreadNotifs);
    b.classList.remove("hidden");
  } else {
    b.textContent = "";
    b.classList.add("hidden");
  }
}

function startNotifPolling() {
  if (state.pollTimer) clearInterval(state.pollTimer);
  if (state.user && state.user.role === "student") {
    state.pollTimer = setInterval(async () => {
      try {
        const n = await get("/api/notifications");
        state.unreadNotifs = n.unread_count || 0;
        state.notifList = n.notifications || [];
        updateBellBadge();
        if (openDropdown === "notif") renderNotifDropdownContent();
      } catch {}
    }, 60000);
  }
}

function renderNotifDropdownContent() {
  const panel = $("#notif_panel");
  if (!panel) return;
  const list = state.notifList || [];
  panel.innerHTML = `
    <div class="dd-head">
      <b>${esc(t("Notifications"))}</b>
      ${state.unreadNotifs > 0 ? `<button type="button" class="link-btn" data-act="readallnotif">${esc(t("Mark all read"))}</button>` : ""}
    </div>
    <div class="dd-body">
      ${list.length ? list.map(n => `
        <button type="button" class="notif-item ${n.is_read ? "" : "unread"}" data-act="opennotif" data-id="${n.id}" data-link="${esc(n.link || "")}">
          <div class="spread"><b>${esc(n.title)}</b><span class="muted sub-meta">${formatDateTime(n.created_at)}</span></div>
          <div class="muted mt-xxs">${esc(n.message)}</div>
        </button>`).join("") : `<div class="dd-empty">${esc(t("No notifications yet."))}</div>`}
    </div>`;
}

function closeDropdowns() {
  openDropdown = null;
  const np = $("#notif_panel");
  const ap = $("#avatar_panel");
  if (np) np.classList.add("hidden");
  if (ap) ap.classList.add("hidden");
  const nb = $("#bell_btn");
  const ab = $("#avatar_btn");
  if (nb) nb.setAttribute("aria-expanded", "false");
  if (ab) ab.setAttribute("aria-expanded", "false");
}

function shell(active, pageTitle, body) {
  const isAdmin = state.user.role === "admin";
  const stNav = [
    ["#/home", t("Recommended"), "home"],
    ["#/scholarships", t("Scholarships"), "list"],
    ["#/what-if", t("What-If"), "sim"],
    ["#/applications", t("My Applications"), "app"],
    ["#/documents", t("Documents"), "doc"],
    ["#/profile", t("Profile"), "user"],
    ["#/settings", t("Settings"), "settings"],
  ];
  const adNav = [
    ["#/admin", t("Dashboard"), "chart"],
    ["#/admin/scholarships", t("Scholarships"), "list"],
    ["#/admin/documents", t("Verify Documents"), "check"],
    ["#/admin/applications", t("Applications"), "app"],
    ["#/admin/profile-requests", t("Profile Requests"), "edit"],
    ["#/admin/profile-fields", t("Profile Requirements"), "sliders"],
    ["#/admin/students", t("Students"), "users"],
    ["#/admin/admins", t("Admins"), "shield"],
    ["#/admin/logs", t("Logs"), "logs"],
  ];
  const links = (isAdmin ? adNav : stNav)
    .map(([h, lbl, ic]) => `<a href="${h}" class="${active === h ? "on" : ""}" ${active === h ? 'aria-current="page"' : ""}>${ico(ic)}<span>${esc(lbl)}</span></a>`)
    .join("");

  document.title = `${pageTitle || BRAND} — ${BRAND}`;

  const notifBell = !isAdmin ? `
    <div class="dd-wrap">
      <button type="button" class="top-icon-btn" id="bell_btn" data-act="togglenotif" aria-label="${esc(t("Notifications"))}" aria-expanded="false" aria-controls="notif_panel">
        ${ico("bell")}
        <span id="bell_badge" class="bell-count ${state.unreadNotifs > 0 ? "" : "hidden"}">${state.unreadNotifs || ""}</span>
      </button>
      <div id="notif_panel" class="dd-panel notif-dd hidden" role="menu" aria-label="${esc(t("Notifications"))}"></div>
    </div>` : "";

  $("#app").innerHTML = `<div class="layout ${mobileNavOpen ? "nav-open" : ""}">
    <aside class="side" id="sidebar" aria-label="Sidebar navigation">
      <a class="brandlogo" href="#/" aria-label="${BRAND} home">${logoImg()}</a>
      <nav aria-label="Main">${links}</nav>
      <span class="sp"></span>
      <div class="side-foot">
        <button type="button" class="side-tool-btn" data-act="togglelang">${document.documentElement.lang === "ta" ? "English" : "தமிழ்"}</button>
      </div>
    </aside>
    <div class="main-col">
      <header class="topbar">
        <div class="row">
          <button type="button" class="top-icon-btn mobile-only" id="menu_btn" data-act="togglemenu" aria-label="Toggle navigation">${ico("menu")}</button>
          <span class="topbar-title">${esc(pageTitle || BRAND)}</span>
        </div>
        <div class="row">
          ${notifBell}
          <div class="dd-wrap">
            <button type="button" class="avatar-btn" id="avatar_btn" data-act="toggleavatar" aria-expanded="false" aria-controls="avatar_panel">
              <span class="av">${esc(initials(state.user.name))}</span>
              <span class="av-name">${esc(state.user.name)}</span>
            </button>
            <div id="avatar_panel" class="dd-panel avatar-dd hidden" role="menu">
              <div class="dd-head">
                <div><b>${esc(state.user.name)}</b><div class="muted sub-meta">${esc(state.user.email)}</div></div>
              </div>
              <div class="dd-body">
                ${!isAdmin ? `<a class="dd-item" href="#/settings">${ico("settings")}<span>${esc(t("Settings"))}</span></a>` : ""}
                <button type="button" class="dd-item" data-act="changepw">${ico("lock")}<span>${esc(t("Change password"))}</span></button>
                <button type="button" class="dd-item" data-act="togglelang">${ico("sliders")}<span>${document.documentElement.lang === "ta" ? "English" : "தமிழ் (Tamil)"}</span></button>
                <button type="button" class="dd-item dd-danger" data-act="logout">${ico("logout")}<span>${esc(t("Log out"))}</span></button>
              </div>
            </div>
          </div>
        </div>
      </header>
      <main id="main_content">
        ${body}
        <footer class="site-foot"><b>${BRAND}</b> &middot; ${TAGLINE} &copy; ${new Date().getFullYear()}</footer>
      </main>
    </div>
  </div>`;
  openDropdown = null;
}

async function route() {
  closeModal();
  closeDropdowns();
  mobileNavOpen = false;
  const h = location.hash || "#/";
  const [, p1, p2] = h.match(/^#\/([^/]*)\/?(.*)$/) || [];
  const routeChanged = h !== state.lastRoute;
  state.lastRoute = h;

  if (state.user === null) await loadUser();

  if (!state.user) {
    if (state.pollTimer) { clearInterval(state.pollTimer); state.pollTimer = null; }
    const mode = p1 === "register" ? "register" : p1 === "forgot" ? "forgot" : p1 === "verify" ? "verify" : "login";
    return renderAuthPage(mode, async () => {
      await loadUser();
      await refreshMeta();
      startNotifPolling();
      location.hash = state.user.role === "admin" ? "#/admin" : "#/home";
    });
  }

  startNotifPolling();

  if (p1 === "login" || p1 === "register" || p1 === "forgot" || p1 === "verify" || !p1) {
    location.hash = state.user.role === "admin" ? "#/admin" : "#/home";
    return;
  }

  const adminOnly = p1 === "admin";
  if ((adminOnly && state.user.role !== "admin") || (!adminOnly && state.user.role === "admin")) {
    location.hash = state.user.role === "admin" ? "#/admin" : "#/home";
    return;
  }

  if (routeChanged) {
    shell("#" + h.slice(1), "", skeletonCard());
  }

  try {
    if (p1 === "home") { await refreshMeta(); await renderHome(shell); }
    else if (p1 === "scholarships") { await refreshMeta(); await renderScholarships(shell); }
    else if (p1 === "scholarship") { await refreshMeta(); await renderScholarshipDetail(shell, +p2); }
    else if (p1 === "what-if") await renderWhatIf(shell);
    else if (p1 === "profile") await renderProfile(shell);
    else if (p1 === "settings") await renderSettings(shell);
    else if (p1 === "documents") await renderDocuments(shell);
    else if (p1 === "applications") await renderApplications(shell);
    else if (p1 === "admin") {
      if (!p2) await renderAdminDashboard(shell);
      else if (p2 === "scholarships") await renderAdminScholarships(shell);
      else if (p2 === "documents") await renderAdminDocs(shell);
      else if (p2 === "applications") await renderAdminApps(shell);
      else if (p2 === "profile-requests") await renderAdminProfileRequests(shell);
      else if (p2 === "profile-fields") await renderAdminProfileFields(shell);
      else if (p2 === "students") await renderAdminStudents(shell);
      else if (p2 === "admins") await renderAdminAdmins(shell);
      else if (p2 === "logs") await renderAdminLogs(shell);
      else { location.hash = "#/admin"; return; }
    } else {
      location.hash = state.user.role === "admin" ? "#/admin" : "#/home";
      return;
    }
    if (routeChanged) window.scrollTo(0, 0);
  } catch (err) {
    shell(h, BRAND, errorCard(err.message || "Something went wrong."));
  }
}

state.renderCurrent = route;

/* ---------- global delegated events (ZERO inline onclick!) ---------- */
document.addEventListener("keydown", e => {
  if (e.key === "Escape" && openDropdown) closeDropdowns();
});

document.addEventListener("click", async e => {
  // Password show/hide toggle
  const pwBtn = e.target.closest("[data-toggle-pw]");
  if (pwBtn) {
    const inp = document.getElementById(pwBtn.dataset.togglePw);
    if (inp) {
      inp.type = inp.type === "password" ? "text" : "password";
      pwBtn.setAttribute("aria-label", inp.type === "password" ? "Show password" : "Hide password");
    }
    return;
  }

  // Close open dropdown if clicking outside
  if (openDropdown && !e.target.closest(".dd-wrap")) {
    closeDropdowns();
  }

  const el = e.target.closest("[data-act]");
  if (!el) return;
  const a = el.dataset.act;
  const id = el.dataset.id;

  // BUG-1: overlay closes modal only when clicking directly on the overlay itself
  if (a === "closemodal") {
    if (el.classList.contains("overlay") && e.target !== el) return;
    closeModal();
    return;
  }
  if (a === "togglemenu") {
    mobileNavOpen = !mobileNavOpen;
    const lay = $(".layout");
    if (lay) lay.classList.toggle("nav-open", mobileNavOpen);
    return;
  }
  if (a === "togglenotif") {
    const wasOpen = openDropdown === "notif";
    closeDropdowns();
    if (!wasOpen) {
      openDropdown = "notif";
      await refreshMeta();
      renderNotifDropdownContent();
      const panel = $("#notif_panel");
      if (panel) panel.classList.remove("hidden");
      el.setAttribute("aria-expanded", "true");
    }
    return;
  }
  if (a === "toggleavatar") {
    const wasOpen = openDropdown === "avatar";
    closeDropdowns();
    if (!wasOpen) {
      openDropdown = "avatar";
      const panel = $("#avatar_panel");
      if (panel) panel.classList.remove("hidden");
      el.setAttribute("aria-expanded", "true");
    }
    return;
  }
  if (a === "retryroute") return route();
  if (a === "togglelang") { toggleLang(); return route(); }
  if (a === "changepw") { closeDropdowns(); return openChangePasswordModal(); }
  if (a === "readallnotif") {
    await post("/api/notifications/read-all");
    state.unreadNotifs = 0;
    state.notifList.forEach(n => { n.is_read = 1; });
    updateBellBadge();
    renderNotifDropdownContent();
    toast("All notifications marked as read");
    return;
  }
  if (a === "opennotif") {
    await post(`/api/notifications/${id}/read`);
    closeDropdowns();
    await refreshMeta();
    const lnk = el.dataset.link;
    if (lnk && lnk.startsWith("#/")) location.hash = lnk;
    else route();
    return;
  }
  if (a === "logout") {
    e.preventDefault();
    closeDropdowns();
    await post("/api/logout");
    state.user = null;
    state.bookmarkSet.clear();
    state.unreadNotifs = 0;
    if (state.pollTimer) { clearInterval(state.pollTimer); state.pollTimer = null; }
    location.hash = "#/login";
    return;
  }
  if (a === "sortrec") return renderHome(shell, id);
  if (a === "bookmark") {
    const sid = Number(id);
    if (state.bookmarkSet.has(sid)) {
      if (await act(() => del("/api/bookmarks/" + sid), "Removed from saved")) {
        state.bookmarkSet.delete(sid);
        el.classList.remove("saved");
        el.setAttribute("aria-pressed", "false");
        const sp = el.querySelector("span"); if (sp) sp.textContent = "Save";
      }
    } else {
      if (await act(() => post("/api/bookmarks/" + sid), "Saved scholarship")) {
        state.bookmarkSet.add(sid);
        el.classList.add("saved");
        el.setAttribute("aria-pressed", "true");
        const sp = el.querySelector("span"); if (sp) sp.textContent = "Saved";
      }
    }
    const sc = $("#saved_cnt"); if (sc) sc.textContent = String(state.bookmarkSet.size);
    return;
  }
  if (a === "apply") {
    if (!await confirmDialog("Submit your application for this scholarship?", { title: "Submit application", confirmLabel: "Submit" })) return;
    const r = await act(() => post(`/api/applications/${id}/submit`), "Application submitted!");
    if (r) location.hash = "#/applications"; else route();
    return;
  }
  if (a === "previewowndoc") return openOwnDocPreview(id, el.dataset.name, el.dataset.mime);
  if (a === "deldoc") return deleteOwnDoc(id, () => renderDocuments(shell));
  if (a === "trackapp") return openTrackAppModal(id, () => renderApplications(shell));

  // Admin actions
  if (a === "newsch") return openScholarshipFormModal(null, () => renderAdminScholarships(shell));
  if (a === "editsch") return openScholarshipFormModal(id, () => renderAdminScholarships(shell));
  if (a === "delsch") return deleteAdminScholarship(id, () => renderAdminScholarships(shell));
  if (a === "aschpage") { state.adminSchState.page = Number(id); return renderAdminScholarships(shell); }
  if (a === "docfilter") { state.adminDocState.status = id; state.adminDocState.page = 1; return renderAdminDocs(shell); }
  if (a === "adocpage") { state.adminDocState.page = Number(id); return renderAdminDocs(shell); }
  if (a === "previewadmindoc") {
    const doc = state.cachedAdminDocs.find(x => String(x.id) === String(id));
    if (doc) openAdminDocPreview(doc, () => renderAdminDocs(shell));
    return;
  }
  if (a === "verifydoc") { if (await act(() => post("/api/verification/" + id, { action: "verify" }), "Document verified")) renderAdminDocs(shell); return; }
  if (a === "rejectdoc") return openRejectDocModal(id, () => renderAdminDocs(shell));
  if (a === "reopendoc") { if (await act(() => post("/api/verification/" + id, { action: "reopen" }), "Document re-opened")) renderAdminDocs(shell); return; }
  if (a === "queue") return renderAdminApps(shell, id);
  if (a === "aapppage") { state.adminAppState.page = Number(id); return renderAdminApps(shell); }
  if (a === "reviewapp") return openAdminAppDetail(id, () => renderAdminApps(shell));
  if (a === "astupage") { state.adminStuState.page = Number(id); return renderAdminStudents(shell); }
  if (a === "viewstudent") return openStudentDetailModal(id);
  if (a === "alogpage") { state.adminLogState.page = Number(id); return renderAdminLogs(shell); }
});

window.addEventListener("hashchange", route);
route();
