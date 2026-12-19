/** Student Documents page (Phase 6 / R9: checklist cards ONLY — no dropdown!). */
import { api, get, del } from "../../api.js";
import { t } from "../../i18n.js";
import { esc, formatDate, badge, toast, act, ico, openModal, renderPreviewBody, confirmDialog, formatBytes } from "../../ui.js";

export async function renderDocuments(shell) {
  const [reqs, allUploaded] = await Promise.all([
    get("/api/documents/requirements"),
    get("/api/documents"),
  ]);

  // Show required checklist cards + any previously uploaded doc not currently in required set (for replacement/visibility)
  const reqSet = new Set(reqs.map(r => r.doc_type));
  const extraDocs = allUploaded.filter(d => !reqSet.has(d.doc_type)).map(d => ({
    ...d,
    document_id: d.id,
    uploaded: true,
    needed_for: ["Previously uploaded"],
  }));
  const cards = [...reqs, ...extraDocs];

  const cardHtml = c => {
    const fileId = `doc_file_${c.doc_type}`;
    const btnLabel = c.uploaded ? t("Replace") : t("Upload");
    return `<article class="card doc-card">
      <div class="spread">
        <div>
          <h3>${esc(c.label)}</h3>
          <div class="muted">Needed for: ${esc((c.needed_for || []).join(", "))}</div>
        </div>
        ${badge(c.uploaded ? c.status : "Missing")}
      </div>
      ${c.remarks ? `<div class="alert a-warn mt-xs"><b>Remark:</b> ${esc(c.remarks)}</div>` : ""}
      ${c.uploaded ? `<div class="muted mt-xs">${esc(c.filename)} · ${formatBytes(c.size_bytes)} · Uploaded ${formatDate(c.uploaded_at)}</div>` : ""}
      <form class="doc-upload-form mt-sm" data-doctype="${esc(c.doc_type)}">
        <label for="${esc(fileId)}" class="muted">PDF, PNG or JPG, up to 2 MB</label>
        <div class="row mt-xs">
          <input type="file" id="${esc(fileId)}" class="grow" accept=".pdf,.png,.jpg,.jpeg">
          <button type="submit" class="btn sm p">${esc(btnLabel)}</button>
        </div>
      </form>
      ${c.uploaded ? `<div class="row mt-sm">
        <button type="button" class="btn sm" data-act="previewowndoc" data-id="${c.document_id}" data-name="${esc(c.filename)}" data-mime="${esc(c.mime_type || "")}">${esc(t("Preview"))}</button>
        <a class="btn sm" href="/api/documents/${c.document_id}/download">${ico("download")} ${esc(t("Download"))}</a>
        ${c.can_delete
          ? `<button type="button" class="btn sm bad" data-act="deldoc" data-id="${c.document_id}">${esc(t("Delete"))}</button>`
          : `<span class="badge" title="${esc(c.delete_blocked_reason || "Cannot delete")}">${ico("lock")} ${c.status === "Verified" ? "Verified" : "In use"}</span>`}
      </div>` : ""}
    </article>`;
  };

  shell("#/documents", t("Documents"), `
    <h1>${esc(t("My documents"))}</h1>
    <p class="muted">Upload only the documents required by scholarships you qualify for or have applied to. PDF, PNG or JPG, up to 2 MB. Replacing a file resets it to Pending verification.</p>
    ${cards.length ? `<div class="grid gc">${cards.map(cardHtml).join("")}</div>` : `
      <div class="card empty">
        <p>${esc(t("No documents are required right now"))}.</p>
        <a class="btn sm p mt-xs" href="#/scholarships">${esc(t("Browse scholarships"))}</a>
      </div>`}
  `);

  document.querySelectorAll(".doc-upload-form").forEach(form => {
    form.addEventListener("submit", async e => {
      e.preventDefault();
      const docType = form.dataset.doctype;
      const input = form.querySelector('input[type="file"]');
      const f = input && input.files[0];
      if (!f) return toast("Choose a file first", true);
      if (f.size > 2 * 1024 * 1024) return toast("File exceeds the 2 MB limit", true);
      const fd = new FormData();
      fd.append("doc_type", docType);
      fd.append("file", f);
      const ok = await act(() => api("POST", "/api/documents", undefined, fd), "Uploaded — awaiting verification");
      if (ok) renderDocuments(shell);
    });
  });
}

export function openOwnDocPreview(id, name, mime) {
  const url = `/api/documents/${id}/view`;
  openModal(`
    <div class="spread">
      <h2 id="modal-title">${esc(name)}</h2>
      <div class="row">
        <a class="btn sm" href="/api/documents/${id}/download">${esc(t("Download"))}</a>
        <button type="button" class="btn sm" data-act="closemodal">${esc(t("Close"))}</button>
      </div>
    </div>
    <div class="mt-sm">${renderPreviewBody(url, name, mime)}</div>
  `, true, name);
}

export async function deleteOwnDoc(id, onDone) {
  const ok = await confirmDialog("Delete this document?", { title: "Delete document", confirmLabel: "Delete", danger: true });
  if (!ok) return;
  if (await act(() => del("/api/documents/" + id), "Document deleted")) onDone();
}
