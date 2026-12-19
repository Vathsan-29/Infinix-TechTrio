/** Student Applications & Track Modal (with in-app confirm dialog for Withdraw). */
import { get, post } from "../../api.js";
import { t } from "../../i18n.js";
import { esc, money, formatDate, formatDateTime, badge, openModal, closeModal, confirmDialog, act, val } from "../../ui.js";

export async function renderApplications(shell) {
  const apps = await get("/api/applications");
  shell("#/applications", t("My Applications"), `
    <h1>${esc(t("My applications"))}</h1>
    <div class="card tw">${apps.length ? `<table>
      <thead><tr><th>Scholarship</th><th>Amount</th><th>Status</th><th>Submitted</th><th>Updated</th><th></th></tr></thead>
      <tbody>${apps.map(a => `<tr>
        <td><b><a href="#/scholarship/${a.scholarship_id}">${esc(a.scholarship)}</a></b>
          ${a.reapply_count ? ' <span class="badge b-info">Re-applied</span>' : ""}
          ${a.remarks ? `<div class="muted">${esc(a.remarks)}</div>` : ""}</td>
        <td>${money(a.amount)}</td>
        <td>${badge(a.status)}</td>
        <td>${formatDate(a.submitted_at)}</td>
        <td>${formatDate(a.last_updated)}</td>
        <td class="right"><button type="button" class="btn sm p" data-act="trackapp" data-id="${a.application_id}">${esc(t("Track"))}</button></td>
      </tr>`).join("")}</tbody></table>`
      : '<div class="empty">You have not applied yet. See your <a href="#/home">recommendations</a>.</div>'}</div>
  `);
}

export async function openTrackAppModal(id, onAfterWithdraw) {
  const a = await get("/api/applications/" + id);
  const steps = a.progress.map(p => `<div class="${p.done ? (p.outcome === "Rejected" ? "bad" : "done") : ""}">${p.stage === "Decision" && p.outcome ? esc(t(p.outcome)) : esc(t(p.stage))}</div>`).join("");
  const canWithdraw = ["Submitted", "Under Review"].includes(a.status);
  const withdrawNote = a.reapply_count >= 1
    ? `<div class="alert a-warn mt-sm">Note: You already used your 1 re-apply chance. Withdrawing again is permanent for this scholarship.</div>`
    : `<div class="muted mt-sm">If you withdraw, you will still have <b>1 chance to re-apply</b> before the deadline.</div>`;

  openModal(`
    <div class="spread">
      <h2 id="modal-title">${esc(a.scholarship)}</h2>
      <button type="button" class="btn sm" data-act="closemodal">${esc(t("Close"))}</button>
    </div>
    <div>${badge(a.status)} · ${money(a.amount)} · ${a.match_score}% match</div>
    <div class="steps">${steps}</div>
    ${a.remarks ? `<div class="alert a-info">${esc(a.remarks)}</div>` : ""}
    <h3>Timeline</h3>
    <ul class="timeline">${a.timeline.map(x => `<li><b>${esc(t(x.status))}</b> <span class="muted">${formatDateTime(x.at)}</span><div class="muted">${esc(x.note || "")}</div></li>`).join("")}</ul>
    ${canWithdraw ? `${withdrawNote}
      <div class="field"><label for="w_reason">Reason for withdrawing (optional)</label><input id="w_reason" type="text"></div>
      <button type="button" class="btn bad mt-sm" id="btn_withdraw">Withdraw application</button>` : ""}
  `, false, a.scholarship);

  const wBtn = document.getElementById("btn_withdraw");
  if (wBtn) {
    wBtn.addEventListener("click", async () => {
      const reason = val("w_reason");
      const ok = await confirmDialog(
        a.reapply_count >= 1
          ? "You already used your re-apply chance. Withdrawing now is permanent. Continue?"
          : "Withdraw this application? You will have 1 chance to re-apply before the deadline.",
        { title: "Withdraw application", confirmLabel: "Withdraw", danger: true }
      );
      if (!ok) return;
      const res = await act(() => post(`/api/applications/${id}/withdraw`, { reason }), "Application withdrawn");
      if (res) {
        closeModal();
        if (onAfterWithdraw) onAfterWithdraw();
      }
    });
  }
}
