/** Admin Verify Documents page (BUG-2 clear auto-check messages, BUG-3 fixed toast verbs, Phase 6 presets + bulk-verify, Phase 9 pagination). */
import { get, post } from "../../api.js";
import { t } from "../../i18n.js";
import { state, DOCS, DOC_STATUSES } from "../../state.js";
import { $, esc, label, formatDate, badge, opts, val, act, toast, openModal, closeModal, confirmDialog, renderPreviewBody, docActionToast, paginationBar } from "../../ui.js";

async function ensurePresets() {
  if (!state.rejectPresets.length) {
    try { state.rejectPresets = await get("/api/verification/reject-presets"); } catch {}
  }
  return state.rejectPresets;
}

export async function openAdminDocPreview(doc, onUpdated) {
  const url = `/api/verification/${doc.id}/file`;
  const presets = await ensurePresets();
  openModal(`
    <div class="spread">
      <div>
        <h2 id="modal-title">${esc(label(doc.doc_type))} — ${esc(doc.filename)}</h2>
        <div class="muted">${esc(doc.student || "")} ${doc.student_email ? `(${esc(doc.student_email)})` : ""} · ${badge(doc.status)}</div>
      </div>
      <div class="row">
        <a class="btn sm" href="${url}" target="_blank" rel="noopener">Open tab</a>
        <button type="button" class="btn sm" data-act="closemodal">${esc(t("Close"))}</button>
      </div>
    </div>
    ${doc.auto_check_problems && doc.auto_check_problems.length ? `<div class="alert a-bad mt-xs"><b>Auto-check problem:</b> ${esc(doc.auto_check_problems.join("; "))}</div>` : ""}
    ${doc.remarks ? `<div class="alert a-info mt-xs">Remarks: ${esc(doc.remarks)}</div>` : ""}
    <div class="mt-sm">${renderPreviewBody(url, doc.filename, doc.mime_type)}</div>
    <div class="chips mt-sm">${presets.map(pr => `<button type="button" class="chip chip-btn" data-preset="${esc(pr)}">${esc(pr)}</button>`).join("")}</div>
    <div class="field">
      <label for="pv_rem">Remarks (required when rejecting; optional when verifying/re-opening)</label>
      <input id="pv_rem" placeholder="Reason or verification note" value="${esc(doc.remarks || "")}">
    </div>
    <div class="row mt-sm">
      ${doc.status !== "Verified" ? `<button type="button" class="btn ok" id="pv_verify">${esc(t("Verify"))}</button>` : ""}
      ${doc.status !== "Rejected" ? `<button type="button" class="btn bad" id="pv_reject">${esc(t("Reject"))}</button>` : ""}
      ${doc.status !== "Pending" ? `<button type="button" class="btn warn" id="pv_reopen">${esc(t("Re-open"))}</button>` : ""}
    </div>
  `, true, doc.filename);

  document.querySelectorAll("[data-preset]").forEach(btn => {
    btn.addEventListener("click", () => {
      const inp = $("#pv_rem");
      if (inp) inp.value = btn.dataset.preset;
    });
  });

  const runAction = async action => {
    const res = await act(() => post(`/api/verification/${doc.id}`, { action, remarks: val("pv_rem") }), docActionToast(action));
    if (res) {
      closeModal();
      if (onUpdated) onUpdated();
    }
  };
  if ($("#pv_verify")) $("#pv_verify").addEventListener("click", () => runAction("verify"));
  if ($("#pv_reject")) $("#pv_reject").addEventListener("click", () => runAction("reject"));
  if ($("#pv_reopen")) $("#pv_reopen").addEventListener("click", () => runAction("reopen"));
}

export async function openRejectDocModal(docId, onDone) {
  const presets = await ensurePresets();
  openModal(`
    <div class="spread">
      <h2 id="modal-title">Reject document</h2>
      <button type="button" class="btn sm" data-act="closemodal">${esc(t("Close"))}</button>
    </div>
    <p class="muted mt-xs">Quick reason presets:</p>
    <div class="chips mt-xs">${presets.map(pr => `<button type="button" class="chip chip-btn" data-preset="${esc(pr)}">${esc(pr)}</button>`).join("")}</div>
    <form id="rjForm" class="mt-sm">
      <div class="field">
        <label for="rj_rem">Rejection reason (shown to student) *</label>
        <textarea id="rj_rem" rows="3" placeholder="e.g. Blurry scan, name mismatch, expired certificate"></textarea>
      </div>
      <div class="row mt-md">
        <button type="submit" class="btn bad">Confirm reject</button>
        <button type="button" class="btn" data-act="closemodal">${esc(t("Cancel"))}</button>
      </div>
    </form>
  `, false, "Reject document");

  document.querySelectorAll("[data-preset]").forEach(btn => {
    btn.addEventListener("click", () => {
      const inp = $("#rj_rem");
      if (inp) inp.value = btn.dataset.preset;
    });
  });

  $("#rjForm").addEventListener("submit", async e => {
    e.preventDefault();
    const res = await act(() => post(`/api/verification/${docId}`, { action: "reject", remarks: val("rj_rem") }), "Document rejected");
    if (res) { closeModal(); if (onDone) onDone(); }
  });
}

export async function renderAdminDocs(shell) {
  const st = state.adminDocState;
  const qs = new URLSearchParams({
    status: st.status, sort: st.sort, page: String(st.page), per_page: "20",
  });
  if (st.doc_type) qs.set("doc_type", st.doc_type);
  if (st.q) qs.set("q", st.q);
  const res = await get("/api/verification/all?" + qs.toString());
  const list = Array.isArray(res) ? res : (res.items || []);
  const counts = res.counts || { All: list.length, Pending: 0, Verified: 0, Rejected: 0 };
  state.cachedAdminDocs = list;

  shell("#/admin/documents", t("Verify Documents"), `
    <div class="spread">
      <h1>${esc(t("Verify Documents"))}</h1>
      ${counts.Pending > 0 ? `<button type="button" class="btn ok sm" id="btn_bulk_verify">${esc(t("Verify all clean"))} (${counts.Pending})</button>` : ""}
    </div>
    <div class="tabs" role="tablist">${DOC_STATUSES.map(s => `<button type="button" role="tab" aria-selected="${s === st.status}" class="tab-btn ${s === st.status ? "on" : ""}" data-act="docfilter" data-id="${s}">${esc(t(s))} (${counts[s] ?? 0})</button>`).join("")}</div>
    <div class="card"><form id="adoc_form" class="filter-bar">
      <label class="sr-only" for="adoc_q">Search documents</label>
      <input id="adoc_q" class="grow" placeholder="Search student, email or filename" value="${esc(st.q)}">
      <label class="sr-only" for="adoc_type">Document type</label>
      <select id="adoc_type" class="w-md">${opts(DOCS, st.doc_type, "All document types")}</select>
      <label class="sr-only" for="adoc_sort">Sort</label>
      <select id="adoc_sort" class="w-md">
        <option value="priority" ${st.sort === "priority" ? "selected" : ""}>Sort: Pending first</option>
        <option value="newest" ${st.sort === "newest" ? "selected" : ""}>Sort: Newest uploaded</option>
        <option value="oldest" ${st.sort === "oldest" ? "selected" : ""}>Sort: Oldest uploaded</option>
        <option value="student" ${st.sort === "student" ? "selected" : ""}>Sort: Student A–Z</option>
      </select>
      <button type="submit" class="btn p">${esc(t("Search"))}</button>
      <button type="button" class="btn" id="adoc_reset">${esc(t("Reset"))}</button>
    </form></div>
    <div class="card tw">${list.length ? `<table>
      <thead><tr><th>Student</th><th>Type</th><th>File</th><th>Status</th><th>Uploaded</th><th>Auto-check</th><th></th></tr></thead>
      <tbody>${list.map(d => `<tr>
        <td><b>${esc(d.student)}</b><div class="muted">${esc(d.student_email || "")}</div></td>
        <td>${esc(label(d.doc_type))}</td>
        <td>${esc(d.filename)}</td>
        <td>${badge(d.status)}${d.remarks ? `<div class="muted">${esc(d.remarks)}</div>` : ""}${d.reviewed_at ? `<div class="muted sub-meta">Reviewed ${formatDate(d.reviewed_at)}</div>` : ""}</td>
        <td>${formatDate(d.uploaded_at)}</td>
        <td>${d.auto_check_problems.length ? `<span class="badge b-bad">${esc(d.auto_check_problems.join("; "))}</span>` : badge("Looks fine", "ok")}</td>
        <td class="right nowrap">
          <button type="button" class="btn sm" data-act="previewadmindoc" data-id="${d.id}">${esc(t("Preview"))}</button>
          ${d.status === "Pending"
            ? `<button type="button" class="btn sm ok" data-act="verifydoc" data-id="${d.id}">${esc(t("Verify"))}</button> <button type="button" class="btn sm bad" data-act="rejectdoc" data-id="${d.id}">${esc(t("Reject"))}</button>`
            : `<button type="button" class="btn sm warn" data-act="reopendoc" data-id="${d.id}">${esc(t("Re-open"))}</button>`}
        </td>
      </tr>`).join("")}</tbody></table>
      ${paginationBar({ page: res.page || 1, total_pages: res.total_pages || 1, total: res.total ?? list.length, actName: "adocpage" })}`
      : '<div class="empty">No documents match this filter.</div>'}</div>
  `);

  const bulkBtn = $("#btn_bulk_verify");
  if (bulkBtn) {
    bulkBtn.addEventListener("click", async () => {
      if (!await confirmDialog("Verify all pending documents that have no auto-check problems?", { title: "Bulk verify", confirmLabel: "Verify all clean" })) return;
      const r = await act(() => post("/api/verification/bulk-verify", {}));
      if (r) { toast(r.message); renderAdminDocs(shell); }
    });
  }

  const sync = () => {
    st.q = val("adoc_q");
    st.doc_type = $("#adoc_type").value;
    st.sort = $("#adoc_sort").value;
    st.page = 1;
    renderAdminDocs(shell);
  };
  $("#adoc_form").addEventListener("submit", e => { e.preventDefault(); sync(); });
  $("#adoc_type").addEventListener("change", sync);
  $("#adoc_sort").addEventListener("change", sync);
  $("#adoc_reset").addEventListener("click", () => {
    Object.assign(st, { status: "All", doc_type: "", q: "", sort: "priority", page: 1 });
    renderAdminDocs(shell);
  });
}
