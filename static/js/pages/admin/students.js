/** Admin Students directory & detail modal (Phase 7 custom fields, Phase 9 pagination). */
import { get } from "../../api.js";
import { t } from "../../i18n.js";
import { state } from "../../state.js";
import { $, esc, money, label, formatDate, formatDateTime, badge, val, openModal, paginationBar, setProgressWidths } from "../../ui.js";

export async function renderAdminStudents(shell) {
  const st = state.adminStuState;
  const qs = new URLSearchParams({ sort: st.sort, page: String(st.page), per_page: "20" });
  if (st.q) qs.set("q", st.q);
  const res = await get("/api/admin/students?" + qs.toString());
  const list = Array.isArray(res) ? res : (res.items || []);

  shell("#/admin/students", t("Students"), `
    <h1>${esc(t("Students"))} (${res.total ?? list.length})</h1>
    <div class="card"><form id="astu_form" class="filter-bar">
      <label class="sr-only" for="astu_q">Search students</label>
      <input id="astu_q" class="grow" placeholder="Search name, email, category or state" value="${esc(st.q)}">
      <label class="sr-only" for="astu_sort">Sort</label>
      <select id="astu_sort" class="w-md">
        <option value="newest" ${st.sort === "newest" ? "selected" : ""}>Sort: Newest joined</option>
        <option value="name" ${st.sort === "name" ? "selected" : ""}>Sort: Name A–Z</option>
        <option value="pct" ${st.sort === "pct" ? "selected" : ""}>Sort: Profile %</option>
        <option value="apps" ${st.sort === "apps" ? "selected" : ""}>Sort: Applications</option>
      </select>
      <button type="submit" class="btn p">${esc(t("Search"))}</button>
      <button type="button" class="btn" id="astu_reset">${esc(t("Reset"))}</button>
    </form></div>
    <div class="card tw">${list.length ? `<table>
      <thead><tr><th>Student</th><th>Category / State</th><th>Academic &amp; Income</th><th>Profile</th><th>Docs</th><th>Apps</th><th></th></tr></thead>
      <tbody>${list.map(s => `<tr>
        <td><b>${esc(s.name)}</b><div class="muted">${esc(s.email)} ${s.email_verified ? badge("Verified", "ok") : badge("Pending", "warn")}</div></td>
        <td>${esc(s.category || "-")}<div class="muted">${esc(s.state || "-")}</div></td>
        <td>${esc(s.education_level || "-")} · ${s.percentage != null ? `${s.percentage}%` : "-"}<div class="muted">${money(s.family_income)}</div></td>
        <td><b>${s.profile_percent}%</b><div class="bar bar-sm mt-xs"><i data-width="${s.profile_percent}"></i></div></td>
        <td>${s.verified_docs}/${s.document_count} verified</td>
        <td>${s.application_count}</td>
        <td class="right"><button type="button" class="btn sm p" data-act="viewstudent" data-id="${s.id}">View profile</button></td>
      </tr>`).join("")}</tbody></table>
      ${paginationBar({ page: res.page || 1, total_pages: res.total_pages || 1, total: res.total ?? list.length, actName: "astupage" })}`
      : '<div class="empty">No students found.</div>'}</div>
  `);
  setProgressWidths();

  const sync = () => {
    st.q = val("astu_q");
    st.sort = $("#astu_sort").value;
    st.page = 1;
    renderAdminStudents(shell);
  };
  $("#astu_form").addEventListener("submit", e => { e.preventDefault(); sync(); });
  $("#astu_sort").addEventListener("change", sync);
  $("#astu_reset").addEventListener("click", () => {
    Object.assign(st, { q: "", sort: "newest", page: 1 });
    renderAdminStudents(shell);
  });
}

export async function openStudentDetailModal(id) {
  const d = await get("/api/admin/students/" + id);
  const s = d.student, p = d.personal_info || {}, a = d.academic_info || {};
  const custom = d.custom_fields || [];
  openModal(`
    <div class="spread">
      <div><h2 id="modal-title">${esc(s.name)}</h2><div class="muted">${esc(s.email)} · Joined ${formatDate(s.created_at)}</div></div>
      <button type="button" class="btn sm" data-act="closemodal">${esc(t("Close"))}</button>
    </div>
    <div class="mt-sm"><b>Profile completeness: ${d.completeness.percent}%</b><div class="bar ${d.completeness.percent === 100 ? "ok" : "warn"} mt-xs"><i data-width="${d.completeness.percent}"></i></div></div>
    <div class="grid g2 mt-sm">
      <div class="card"><h3>Personal</h3><div class="muted">DOB: ${formatDate(p.dob)} · Gender: ${esc(p.gender || "-")}<br>Category: ${esc(p.category || "-")} · State: ${esc(p.state || "-")}<br>Income: ${money(p.family_income)} · Phone: ${esc(p.phone || "-")}<br>Pincode: ${esc(p.pincode || "-")} · Disability: ${p.has_disability ? "Yes" : "No"}</div></div>
      <div class="card"><h3>Academic</h3><div class="muted">Level: ${esc(a.education_level || "-")}<br>Institution: ${esc(a.institution || "-")}<br>Course: ${esc(a.course || "-")} · Year: ${esc(a.current_year ?? "-")}<br>Percentage: ${a.percentage != null ? `${a.percentage}%` : "-"}</div></div>
    </div>
    ${custom.length ? `<div class="card"><h3>Additional Fields</h3><div class="kv-grid">${custom.map(cf => `<div class="kv"><div class="k">${esc(cf.label)}</div><div class="v">${esc(cf.value)}</div></div>`).join("")}</div></div>` : ""}
    <h3>Documents (${d.documents.length})</h3>
    ${d.documents.length ? `<table><thead><tr><th>Type</th><th>File</th><th>Status</th><th></th></tr></thead><tbody>${d.documents.map(doc => `<tr>
      <td>${esc(label(doc.doc_type))}</td><td>${esc(doc.filename)}</td><td>${badge(doc.status)}</td>
      <td class="right"><a class="btn sm" href="/api/verification/${doc.id}/file" target="_blank" rel="noopener">Open</a></td></tr>`).join("")}</tbody></table>` : '<p class="muted">No documents uploaded.</p>'}
    <h3 class="mt-md">Applications (${d.applications.length})</h3>
    ${d.applications.length ? `<table><thead><tr><th>Scholarship</th><th>Amount</th><th>Score</th><th>Status</th></tr></thead><tbody>${d.applications.map(ap => `<tr>
      <td>${esc(ap.scholarship)}</td><td>${money(ap.amount)}</td><td>${ap.match_score}%</td><td>${badge(ap.status)}</td></tr>`).join("")}</tbody></table>` : '<p class="muted">No applications submitted.</p>'}
    <h3 class="mt-md">Recent Activity Logs</h3>
    ${d.recent_logs.length ? `<ul class="timeline">${d.recent_logs.slice(0, 8).map(l => `<li><b>${esc(label(l.action))}</b> <span class="muted">${formatDateTime(l.created_at)}</span><div class="muted">${esc(l.details || "")}</div></li>`).join("")}</ul>` : '<p class="muted">No logs recorded yet.</p>'}
  `, true, s.name);
  setProgressWidths(document.getElementById("modal-root"));
}
