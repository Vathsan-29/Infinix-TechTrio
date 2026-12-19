/** Admin Activity Logs page (SEC-5 date-range filter + pagination, BUG-4 IST timestamps + CSV export). */
import { get } from "../../api.js";
import { t } from "../../i18n.js";
import { state } from "../../state.js";
import { $, esc, formatDateTime, badge, opts, val, paginationBar } from "../../ui.js";

export async function renderAdminLogs(shell) {
  const st = state.adminLogState;
  const qs = new URLSearchParams({ page: String(st.page), per_page: "20" });
  if (st.q) qs.set("q", st.q);
  if (st.action) qs.set("action", st.action);
  if (st.role) qs.set("role", st.role);
  if (st.from) qs.set("from", st.from);
  if (st.to) qs.set("to", st.to);
  const data = await get("/api/admin/logs?" + qs.toString());

  const exportQs = new URLSearchParams(qs);
  exportQs.delete("page");
  exportQs.delete("per_page");
  const exportUrl = "/api/admin/logs/export?" + exportQs.toString();

  shell("#/admin/logs", t("Activity Logs"), `
    <div class="spread">
      <h1>${esc(t("Activity Logs"))} (${data.total})</h1>
      <a class="btn ok" href="${exportUrl}" download="activity_logs.csv">${esc(t("Export CSV"))} (IST)</a>
    </div>
    <div class="card"><form id="alog_form" class="filter-bar">
      <label class="sr-only" for="alog_q">Search logs</label>
      <input id="alog_q" class="grow" placeholder="Search email, action or details" value="${esc(st.q)}">
      <label class="sr-only" for="alog_act">Action</label>
      <select id="alog_act" class="w-md">${opts(data.actions || [], st.action, "All actions")}</select>
      <label class="sr-only" for="alog_role">Role</label>
      <select id="alog_role" class="w-sm">${opts(["student", "admin", "system"], st.role, "All roles")}</select>
      <label class="sr-only" for="alog_from">From date</label>
      <input id="alog_from" class="w-sm" type="date" value="${esc(st.from)}" title="From date">
      <label class="sr-only" for="alog_to">To date</label>
      <input id="alog_to" class="w-sm" type="date" value="${esc(st.to)}" title="To date">
      <button type="submit" class="btn p">${esc(t("Search"))}</button>
      <button type="button" class="btn" id="alog_reset">${esc(t("Reset"))}</button>
    </form></div>
    <div class="card tw">${data.logs.length ? `<table>
      <thead><tr><th>Timestamp (IST)</th><th>Actor</th><th>Action</th><th>Entity</th><th>Details</th></tr></thead>
      <tbody>${data.logs.map(l => `<tr>
        <td class="nowrap">${formatDateTime(l.created_at)}</td>
        <td>${esc(l.actor_email || "-")}${l.actor_role ? ` <div>${badge(l.actor_role)}</div>` : ""}</td>
        <td><code>${esc(l.action)}</code></td>
        <td>${l.entity_type ? `${esc(l.entity_type)}${l.entity_id ? ` #${l.entity_id}` : ""}` : "-"}</td>
        <td>${esc(l.details || "")}</td>
      </tr>`).join("")}</tbody></table>
      ${paginationBar({ page: data.page || 1, total_pages: data.total_pages || 1, total: data.total, actName: "alogpage" })}`
      : '<div class="empty">No logs match your filter.</div>'}</div>
  `);

  const sync = () => {
    st.q = val("alog_q");
    st.action = $("#alog_act").value;
    st.role = $("#alog_role").value;
    st.from = val("alog_from");
    st.to = val("alog_to");
    st.page = 1;
    renderAdminLogs(shell);
  };
  $("#alog_form").addEventListener("submit", e => { e.preventDefault(); sync(); });
  $("#alog_act").addEventListener("change", sync);
  $("#alog_role").addEventListener("change", sync);
  $("#alog_reset").addEventListener("click", () => {
    Object.assign(st, { q: "", action: "", role: "", from: "", to: "", page: 1 });
    renderAdminLogs(shell);
  });
}
