/** Admin Applications Queue & Review Sheet (BUG-2 auto-check problems, BUG-10 override_reason, BUG-14 no double refresh, Phase 5/7 notes, Phase 9 pagination). */
import { get, post } from "../../api.js";
import { t } from "../../i18n.js";
import { state, STATUSES } from "../../state.js";
import { $, esc, money, label, formatDate, formatDateTime, badge, reasonsList, val, act, toast, openModal, closeModal, paginationBar } from "../../ui.js";
import { openAdminDocPreview, openRejectDocModal } from "./documents.js";

export async function renderAdminApps(shell, statusOverride) {
  if (statusOverride) { state.adminAppState.status = statusOverride; state.adminAppState.page = 1; }
  const st = state.adminAppState;
  const qs = new URLSearchParams({ status: st.status, sort: st.sort, page: String(st.page), per_page: "20" });
  if (st.scholarship_id) qs.set("scholarship_id", st.scholarship_id);
  if (st.q) qs.set("q", st.q);

  const [res, schs] = await Promise.all([
    get("/api/approval/queue?" + qs.toString()),
    get("/api/admin/scholarships"),
  ]);
  const list = Array.isArray(res) ? res : (res.items || []);
  const exportUrl = `/api/approval/export?status=${encodeURIComponent(st.status)}&scholarship_id=${encodeURIComponent(st.scholarship_id)}&q=${encodeURIComponent(st.q)}`;
  const tabs = ["All", ...STATUSES];

  shell("#/admin/applications", t("Applications"), `
    <div class="spread">
      <h1>${esc(t("Applications"))}</h1>
      <a class="btn ok" href="${exportUrl}" download="applications_report.csv">${esc(t("Export CSV"))}</a>
    </div>
    <div class="tabs" role="tablist">${tabs.map(s => `<button type="button" role="tab" aria-selected="${s === st.status}" class="tab-btn ${s === st.status ? "on" : ""}" data-act="queue" data-id="${s}">${esc(t(s))}</button>`).join("")}</div>
    <div class="card"><form id="aapp_form" class="filter-bar">
      <label class="sr-only" for="aapp_q">Search applications</label>
      <input id="aapp_q" class="grow" placeholder="Search student, email or scholarship" value="${esc(st.q)}">
      <label class="sr-only" for="aapp_sch">Scholarship</label>
      <select id="aapp_sch" class="w-lg"><option value="">All scholarships</option>${schs.map(s => `<option value="${s.id}" ${String(s.id) === String(st.scholarship_id) ? "selected" : ""}>${esc(s.name)}</option>`).join("")}</select>
      <label class="sr-only" for="aapp_sort">Sort</label>
      <select id="aapp_sort" class="w-md">
        <option value="score" ${st.sort === "score" ? "selected" : ""}>Sort: Best match</option>
        <option value="amount" ${st.sort === "amount" ? "selected" : ""}>Sort: Highest amount</option>
        <option value="newest" ${st.sort === "newest" ? "selected" : ""}>Sort: Newest</option>
        <option value="oldest" ${st.sort === "oldest" ? "selected" : ""}>Sort: Oldest</option>
      </select>
      <button type="submit" class="btn p">${esc(t("Search"))}</button>
      <button type="button" class="btn" id="aapp_reset">${esc(t("Reset"))}</button>
    </form></div>
    <div class="card tw">${list.length ? `<table>
      <thead><tr><th>Student</th><th>Scholarship</th><th>Match</th><th>Documents</th><th>Status</th><th>Submitted</th><th></th></tr></thead>
      <tbody>${list.map(a => `<tr>
        <td><b>${esc(a.student.name)}</b><div class="muted">${esc(a.student.email)}</div></td>
        <td>${esc(a.scholarship)}<div class="muted">${money(a.amount)}</div></td>
        <td><span class="score">${a.match_score}%</span></td>
        <td>${Object.entries(a.documents).map(([k, v]) => `<div>${esc(label(k))} ${badge(v)}</div>`).join("") || "-"}</td>
        <td>${badge(a.status)}${a.reapply_count ? '<div><span class="badge b-info">Re-applied</span></div>' : ""}</td>
        <td>${formatDate(a.submitted_at)}</td>
        <td class="right"><button type="button" class="btn sm p" data-act="reviewapp" data-id="${a.application_id}">${esc(t("Open"))}</button></td>
      </tr>`).join("")}</tbody></table>
      ${paginationBar({ page: res.page || 1, total_pages: res.total_pages || 1, total: res.total ?? list.length, actName: "aapppage" })}`
      : '<div class="empty">No matching applications.</div>'}</div>
  `);

  const sync = () => {
    st.q = val("aapp_q");
    st.scholarship_id = $("#aapp_sch").value;
    st.sort = $("#aapp_sort").value;
    st.page = 1;
    renderAdminApps(shell);
  };
  $("#aapp_form").addEventListener("submit", e => { e.preventDefault(); sync(); });
  $("#aapp_sch").addEventListener("change", sync);
  $("#aapp_sort").addEventListener("change", sync);
  $("#aapp_reset").addEventListener("click", () => {
    Object.assign(st, { q: "", scholarship_id: "", sort: "score", page: 1 });
    renderAdminApps(shell);
  });
}

export async function openAdminAppDetail(id, onListChanged) {
  const a = await get("/api/approval/" + id);
  const p = a.personal_info || {}, ac = a.academic_info || {}, isOpen = ["Submitted", "Under Review"].includes(a.status);
  const docDetails = a.document_details || [];
  const warnings = a.approval_warnings || [];
  const customFields = a.custom_fields || [];

  const docsHtml = docDetails.length ? `<table><thead><tr><th>Document</th><th>File</th><th>Status</th><th></th></tr></thead><tbody>
    ${docDetails.map(d => `<tr>
      <td><b>${esc(label(d.doc_type))}</b></td>
      <td>${d.uploaded ? esc(d.filename) : '<span class="muted">Not uploaded</span>'}</td>
      <td>${badge(d.status)}${d.remarks ? `<div class="muted">${esc(d.remarks)}</div>` : ""}${d.auto_check_problems && d.auto_check_problems.length ? `<div class="badge b-bad mt-xs">${esc(d.auto_check_problems.join("; "))}</div>` : ""}</td>
      <td class="right nowrap">
        ${d.uploaded ? `<button type="button" class="btn sm" data-sheet-preview="${d.document_id}">${esc(t("Preview"))}</button> ` : ""}
        ${d.uploaded && d.status === "Pending" ? `<button type="button" class="btn sm ok" data-sheet-verify="${d.document_id}">${esc(t("Verify"))}</button> <button type="button" class="btn sm bad" data-sheet-reject="${d.document_id}">${esc(t("Reject"))}</button>` : ""}
        ${d.uploaded && d.status !== "Pending" ? `<button type="button" class="btn sm warn" data-sheet-reopen="${d.document_id}">${esc(t("Re-open"))}</button>` : ""}
      </td>
    </tr>`).join("")}</tbody></table>` : '<span class="muted">No documents required.</span>';

  const customHtml = customFields.length ? `
    <div class="mt-sm"><h3>Additional Profile Fields</h3>
      <div class="kv-grid">${customFields.map(cf => `<div class="kv"><div class="k">${esc(cf.label)}</div><div class="v">${esc(cf.value)}</div></div>`).join("")}</div>
    </div>` : "";

  openModal(`
    <div class="spread">
      <h2 id="modal-title">${esc(a.scholarship)}</h2>
      <button type="button" class="btn sm" data-act="closemodal">${esc(t("Close"))}</button>
    </div>
    <div>${badge(a.status)} · ${money(a.amount)} · <span class="score">${a.match_score}% match</span></div>
    ${a.profile_changed_after_submit ? '<div class="alert a-warn mt-sm">Note: This student\'s profile was updated after this application was submitted. Review the live eligibility check carefully.</div>' : ""}
    <div class="grid g2 mt-sm">
      <div><h3>Student</h3><div><b>${esc(a.student.name)}</b><div class="muted">${esc(a.student.email)}</div>
        <div class="muted">Category: ${esc(p.category || "-")} · Gender: ${esc(p.gender || "-")} · State: ${esc(p.state || "-")}<br>Income: ${money(p.family_income)} · Disability: ${p.has_disability ? "Yes" : "No"}<br>
        ${esc(ac.education_level || "-")} · ${esc(ac.course || "-")} · ${ac.percentage ?? "-"}%</div></div></div>
      <div><h3>Eligibility re-check ${badge(a.eligibility.eligible ? "eligible" : "not_eligible")}</h3>${reasonsList(a.eligibility.reasons)}</div>
    </div>
    ${customHtml}
    <h3 class="mt-md">Documents</h3>${docsHtml}
    ${isOpen && a.approval_blockers.length ? `<div class="alert a-warn mt-sm"><b>Cannot approve yet:</b>${reasonsList(a.approval_blockers)}</div>` : ""}
    ${isOpen && warnings.length ? `<div class="alert a-bad mt-sm"><b>Approval warnings (override reason required):</b>${reasonsList(warnings)}
      <div class="field mt-xs"><label for="d_override">Override reason (required to approve despite warnings)</label><input id="d_override" type="text" placeholder="Explain why you are approving this override"></div>
    </div>` : ""}
    <h3 class="mt-md">History</h3><ul class="timeline">${a.history.map(h => `<li><b>${esc(t(h.status))}</b> <span class="muted">${formatDateTime(h.changed_at)}</span><div class="muted">${esc(h.note || "")}</div></li>`).join("")}</ul>
    ${isOpen ? `
      <div class="field"><label for="d_rem">Remarks (required to reject)</label><textarea id="d_rem" rows="2"></textarea></div>
      <div id="d_err" class="alert a-bad hidden mt-xs" role="alert"></div>
      <div class="row mt-sm">
        ${a.status === "Submitted" ? `<button type="button" class="btn" id="btn_startreview">Start review</button>` : ""}
        <button type="button" class="btn ok" id="btn_approve" ${a.approval_blockers.length ? "disabled" : ""}>${esc(t("Approve"))}</button>
        <button type="button" class="btn bad" id="btn_reject">${esc(t("Reject"))}</button>
      </div>`
      : `<div class="alert a-info mt-sm">Decision is final. ${esc(a.remarks || "")}</div>`}
  `, true, a.scholarship);

  // Refresh sheet only (BUG-14: avoid double refetching list on every doc action; list updates when modal closes or decision made)
  let dirty = false;
  const refreshSheet = () => openAdminAppDetail(id, onListChanged);

  document.querySelectorAll("[data-sheet-preview]").forEach(btn => {
    btn.addEventListener("click", async () => {
      const docId = btn.dataset.sheetPreview;
      const d = docDetails.find(x => String(x.document_id) === String(docId));
      if (!d) return;
      openAdminDocPreview({
        id: d.document_id, doc_type: d.doc_type, filename: d.filename, mime_type: d.mime_type,
        status: d.status, remarks: d.remarks, student: a.student.name, student_email: a.student.email,
        auto_check_problems: d.auto_check_problems || [],
      }, () => { dirty = true; refreshSheet(); });
    });
  });
  document.querySelectorAll("[data-sheet-verify]").forEach(btn => {
    btn.addEventListener("click", async () => {
      if (await act(() => post(`/api/verification/${btn.dataset.sheetVerify}`, { action: "verify" }), "Document verified")) {
        dirty = true;
        refreshSheet();
      }
    });
  });
  document.querySelectorAll("[data-sheet-reject]").forEach(btn => {
    btn.addEventListener("click", () => openRejectDocModal(btn.dataset.sheetReject, () => { dirty = true; refreshSheet(); }));
  });
  document.querySelectorAll("[data-sheet-reopen]").forEach(btn => {
    btn.addEventListener("click", async () => {
      if (await act(() => post(`/api/verification/${btn.dataset.sheetReopen}`, { action: "reopen" }), "Document re-opened")) {
        dirty = true;
        refreshSheet();
      }
    });
  });

  const srBtn = $("#btn_startreview");
  if (srBtn) {
    srBtn.addEventListener("click", async () => {
      if (await act(() => post(`/api/approval/${id}/review`), "Review started")) {
        if (onListChanged) await onListChanged();
        refreshSheet();
      }
    });
  }
  const appBtn = $("#btn_approve");
  if (appBtn) {
    appBtn.addEventListener("click", async () => {
      const errEl = $("#d_err");
      errEl.classList.add("hidden");
      const body = { decision: "approve", remarks: val("d_rem"), override_reason: val("d_override") };
      try {
        await post(`/api/approval/${id}/decide`, body);
        toast("Application approved");
        closeModal();
        if (onListChanged) onListChanged();
      } catch (err) {
        errEl.textContent = err.message;
        errEl.classList.remove("hidden");
      }
    });
  }
  const rejBtn = $("#btn_reject");
  if (rejBtn) {
    rejBtn.addEventListener("click", async () => {
      const errEl = $("#d_err");
      const rem = val("d_rem");
      if (!rem) {
        errEl.textContent = "Please enter a rejection reason in Remarks above.";
        errEl.classList.remove("hidden");
        return;
      }
      errEl.classList.add("hidden");
      if (await act(() => post(`/api/approval/${id}/decide`, { decision: "reject", remarks: rem }), "Application rejected")) {
        closeModal();
        if (onListChanged) onListChanged();
      }
    });
  }
  if (dirty && onListChanged) onListChanged();
}
