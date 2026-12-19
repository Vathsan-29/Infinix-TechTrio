/** Admin Profile Change Requests page (Phase 5 / R10). */
import { get, post } from "../../api.js";
import { t } from "../../i18n.js";
import { state } from "../../state.js";
import { $, esc, label, formatDateTime, badge, val, toast, openModal, closeModal } from "../../ui.js";

const REQ_TABS = ["Pending", "Approved", "Rejected", "Used", "Cancelled", "All"];

function openDecisionModal(req, onDone) {
  openModal(`
    <div class="spread">
      <h2 id="modal-title">Review profile edit request</h2>
      <button type="button" class="btn sm" data-act="closemodal">${esc(t("Close"))}</button>
    </div>
    <div class="kv-grid mt-sm">
      <div class="kv"><div class="k">Student</div><div class="v">${esc(req.student_name)}<div class="muted">${esc(req.student_email)}</div></div></div>
      <div class="kv"><div class="k">Section</div><div class="v">${esc(label(req.section))}</div></div>
      <div class="kv"><div class="k">Requested</div><div class="v">${formatDateTime(req.requested_at)}</div></div>
      <div class="kv"><div class="k">Status</div><div class="v">${badge(req.status)}</div></div>
    </div>
    <div class="card mt-sm"><b>Student reason:</b><p class="mt-xs">${esc(req.reason)}</p></div>
    ${req.status === "Pending" ? `
      <div class="field">
        <label for="pr_note">Admin note (required to reject; optional to approve)</label>
        <textarea id="pr_note" rows="2" placeholder="Provide guidance or reason"></textarea>
      </div>
      <div id="pr_err" class="alert a-bad hidden mt-xs" role="alert"></div>
      <div class="row mt-md">
        <button type="button" class="btn ok" id="pr_approve">${esc(t("Approve"))} (unlock 48h)</button>
        <button type="button" class="btn bad" id="pr_reject">${esc(t("Reject"))}</button>
      </div>
    ` : `<div class="alert a-info mt-sm">Admin note: ${esc(req.admin_note || "-")}</div>`}
  `, false, "Review profile edit request");

  const decide = async decision => {
    const errEl = $("#pr_err");
    errEl.classList.add("hidden");
    const note = val("pr_note");
    if (decision === "reject" && !note) {
      errEl.textContent = "A note is required when rejecting a request.";
      errEl.classList.remove("hidden");
      return;
    }
    try {
      await post(`/api/admin/profile-requests/${req.id}/decide`, { decision, note });
      closeModal();
      toast(`Request ${decision === "approve" ? "approved — unlocked for 48 hours" : "rejected"}.`);
      onDone();
    } catch (err) {
      errEl.textContent = err.message;
      errEl.classList.remove("hidden");
    }
  };
  if ($("#pr_approve")) $("#pr_approve").addEventListener("click", () => decide("approve"));
  if ($("#pr_reject")) $("#pr_reject").addEventListener("click", () => decide("reject"));
}

export async function renderAdminProfileRequests(shell, statusOverride) {
  if (statusOverride) state.adminReqState.status = statusOverride;
  const st = state.adminReqState;
  const list = await get("/api/admin/profile-requests?status=" + encodeURIComponent(st.status));

  shell("#/admin/profile-requests", t("Profile Requests"), `
    <h1>${esc(t("Profile Requests"))}</h1>
    <p class="muted">Approving a request unlocks that student's profile section for 48 hours or until their next save, then it re-locks automatically.</p>
    <div class="tabs" role="tablist">${REQ_TABS.map(s => `<button type="button" role="tab" aria-selected="${s === st.status}" class="tab-btn ${s === st.status ? "on" : ""}" data-req-tab="${s}">${esc(t(s))}</button>`).join("")}</div>
    <div class="card tw">${list.length ? `<table>
      <thead><tr><th>Student</th><th>Section</th><th>Reason</th><th>Status</th><th>Requested</th><th></th></tr></thead>
      <tbody>${list.map(r => `<tr>
        <td><b>${esc(r.student_name)}</b><div class="muted">${esc(r.student_email)}</div></td>
        <td>${esc(label(r.section))}</td>
        <td>${esc(r.reason)}</td>
        <td>${badge(r.status)}${r.admin_note ? `<div class="muted">${esc(r.admin_note)}</div>` : ""}</td>
        <td class="nowrap">${formatDateTime(r.requested_at)}</td>
        <td class="right"><button type="button" class="btn sm p" data-open-pr="${r.id}">${r.status === "Pending" ? "Review" : "Details"}</button></td>
      </tr>`).join("")}</tbody></table>`
      : '<div class="empty">No profile change requests in this tab.</div>'}</div>
  `);

  document.querySelectorAll("[data-req-tab]").forEach(btn => {
    btn.addEventListener("click", () => renderAdminProfileRequests(shell, btn.dataset.reqTab));
  });
  document.querySelectorAll("[data-open-pr]").forEach(btn => {
    btn.addEventListener("click", () => {
      const req = list.find(x => String(x.id) === String(btn.dataset.openPr));
      if (req) openDecisionModal(req, () => renderAdminProfileRequests(shell));
    });
  });
}
