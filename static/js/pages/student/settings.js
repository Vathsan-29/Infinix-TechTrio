/** Student Settings page (Phase 5 / R10 & Phase 7 dynamic fields):
 *  1. Account (name, email + Verified badge, Change password)
 *  2. Profile (view, Edit if unlocked, or Request edit if locked)
 *  3. Language (English / Tamil)
 */
import { get, post, put, del } from "../../api.js";
import { t, getLang, setLang } from "../../i18n.js";
import { state } from "../../state.js";
import { $, esc, money, formatDate, formatDateTime, badge, opts, ico, val, toast, act, openModal, closeModal, confirmDialog } from "../../ui.js";
import { openChangePasswordModal } from "../auth.js";

function renderDynamicInput(f, value) {
  const id = `sf_${f.section}_${f.key}`;
  const reqMark = f.is_required ? " *" : "";
  const help = f.help_text ? `<small class="field-help">${esc(f.help_text)}</small>` : "";
  if (f.type === "checkbox") {
    const checked = value === 1 || value === "1" || value === true;
    return `<div class="field field-bottom"><label class="chk"><input type="checkbox" id="${esc(id)}" data-key="${esc(f.key)}" ${checked ? "checked" : ""}>${esc(f.label)}${reqMark}</label>${help}</div>`;
  }
  if (f.type === "select" && Array.isArray(f.options)) {
    return `<div class="field"><label for="${esc(id)}">${esc(f.label)}${reqMark}</label><select id="${esc(id)}" data-key="${esc(f.key)}">${opts(f.options, value, "Select")}</select>${help}</div>`;
  }
  const type = f.type === "number" ? "number" : f.type === "date" ? "date" : "text";
  const step = f.key === "percentage" ? 'step="0.01" min="0" max="100"' : f.key === "family_income" ? 'step="any" min="0"' : f.key === "current_year" ? 'step="1" min="1" max="15"' : "";
  return `<div class="field"><label for="${esc(id)}">${esc(f.label)}${reqMark}</label><input id="${esc(id)}" data-key="${esc(f.key)}" type="${type}" ${step} value="${esc(value ?? "")}">${help}</div>`;
}

function readSectionPayload(fields, section) {
  const builtIn = {};
  const custom = {};
  const coreKeys = new Set([
    "full_name", "dob", "gender", "category", "phone", "pincode", "address", "state",
    "family_income", "has_disability", "education_level", "institution", "course",
    "current_year", "percentage",
  ]);
  for (const f of fields) {
    const el = document.getElementById(`sf_${section}_${f.key}`);
    if (!el) continue;
    const v = f.type === "checkbox" ? el.checked : el.value.trim();
    if (coreKeys.has(f.key)) builtIn[f.key] = v;
    else custom[f.key] = v;
  }
  return { ...builtIn, custom_fields: custom };
}

function openRequestEditModal(section, onDone) {
  openModal(`
    <div class="spread">
      <h2 id="modal-title">Request edit: ${esc(section)} profile</h2>
      <button type="button" class="btn sm" data-act="closemodal">${esc(t("Close"))}</button>
    </div>
    <p class="muted">Explain why you need to update your locked ${esc(section)} details. Once approved by an admin, this section unlocks for 48 hours or until your next save.</p>
    <form id="pcrForm" class="mt-sm">
      <div class="field">
        <label for="pcr_reason">Reason *</label>
        <textarea id="pcr_reason" rows="3" placeholder="e.g. Updated income certificate issued, corrected marksheet percentage"></textarea>
      </div>
      <div id="pcr_err" class="alert a-bad hidden mt-sm" role="alert"></div>
      <div class="row mt-md">
        <button type="submit" class="btn p">Submit request</button>
        <button type="button" class="btn" data-act="closemodal">${esc(t("Cancel"))}</button>
      </div>
    </form>
  `, false, "Request profile edit");

  $("#pcrForm").addEventListener("submit", async e => {
    e.preventDefault();
    const errEl = $("#pcr_err");
    errEl.classList.add("hidden");
    try {
      await post("/api/profile/change-requests", { section, reason: val("pcr_reason") });
      closeModal();
      toast("Change request submitted for admin approval.");
      onDone();
    } catch (err) {
      errEl.textContent = err.message;
      errEl.classList.remove("hidden");
    }
  });
}

let editingSection = null;

export async function renderSettings(shell) {
  const [p, a, fields, lock, reqs] = await Promise.all([
    get("/api/profile/personal"),
    get("/api/profile/academic"),
    get("/api/profile/fields"),
    get("/api/profile/lock-status"),
    get("/api/profile/change-requests"),
  ]);
  const u = state.user;
  const pFields = fields.filter(f => f.section === "personal");
  const aFields = fields.filter(f => f.section === "academic");
  const custom = { ...(p.custom_fields || {}), ...(a.custom_fields || {}) };

  const sectionCard = (secName, title, fList, data, secLock) => {
    const isEditing = editingSection === secName && secLock.can_edit;
    const statusBadge = secLock.locked && !secLock.can_edit
      ? `<span class="badge b-warn">${ico("lock")} ${esc(t("Locked"))}</span>`
      : secLock.locked && secLock.can_edit
        ? `<span class="badge b-ok">Unlocked until ${formatDateTime(secLock.unlocked_until)}</span>`
        : `<span class="badge b-info">Editable (locks after first save)</span>`;

    const actionBtn = isEditing ? "" : (secLock.can_edit
      ? `<button type="button" class="btn sm p" data-edit-sec="${secName}">${ico("edit")} ${esc(t("Edit"))}</button>`
      : (lock.pending_request
          ? `<span class="muted">Request pending review</span>`
          : `<button type="button" class="btn sm" data-req-sec="${secName}">${ico("lock")} ${esc(t("Request edit"))}</button>`));

    const body = isEditing ? `
      <form id="form_${secName}" class="mt-sm">
        <div class="alert a-info">Saving this section will lock it. Future changes require an admin-approved edit request.</div>
        <div class="form2">
          ${fList.map(f => renderDynamicInput(f, f.key in data ? data[f.key] : (f.key === "full_name" ? u.name : custom[f.key]))).join("")}
        </div>
        <div id="err_${secName}" class="alert a-bad hidden mt-sm" role="alert"></div>
        <div class="row mt-md">
          <button type="submit" class="btn p">${esc(t("Save"))} &amp; lock</button>
          <button type="button" class="btn" id="cancel_${secName}">${esc(t("Cancel"))}</button>
        </div>
      </form>` : `
      <div class="kv-grid mt-sm">
        ${fList.map(f => {
          const raw = f.key in data ? data[f.key] : custom[f.key];
          let v = "-";
          if (f.type === "checkbox") v = raw === 1 || raw === "1" || raw === true ? "Yes" : "No";
          else if (f.key === "family_income" && raw != null && raw !== "") v = money(raw);
          else if (f.key === "percentage" && raw != null && raw !== "") v = `${raw}%`;
          else if (f.type === "date" && raw) v = formatDate(raw);
          else if (raw != null && raw !== "") v = esc(raw);
          return `<div class="kv"><div class="k">${esc(f.label)}</div><div class="v">${v}</div></div>`;
        }).join("")}
      </div>`;

    return `<div class="card">
      <div class="spread"><div><h2>${esc(title)}</h2>${statusBadge}</div>${actionBtn}</div>
      ${body}
    </div>`;
  };

  const pendingBanner = lock.pending_request ? `
    <div class="alert a-warn spread">
      <div><b>Pending edit request (${esc(lock.pending_request.section)}):</b> ${esc(lock.pending_request.reason)}</div>
      <button type="button" class="btn sm bad" id="btn_cancel_pcr" data-id="${lock.pending_request.id}">Cancel request</button>
    </div>` : "";

  shell("#/settings", t("Settings"), `
    <h1>${esc(t("Settings"))}</h1>
    <div class="card">
      <h2>${esc(t("Account"))}</h2>
      <div class="kv-grid mt-xs">
        <div class="kv"><div class="k">Name</div><div class="v">${esc(u.name)}</div></div>
        <div class="kv"><div class="k">Email</div><div class="v">${esc(u.email)} ${u.email_verified ? badge("Verified", "ok") : badge("Pending", "warn")}</div></div>
        <div class="kv"><div class="k">Role</div><div class="v">${esc(label(u.role))}</div></div>
      </div>
      <div class="mt-md"><button type="button" class="btn" id="btn_cp_settings">${ico("lock")} ${esc(t("Change password"))}</button></div>
    </div>

    ${pendingBanner}
    ${sectionCard("personal", t("Personal information"), pFields, p, lock.personal)}
    ${sectionCard("academic", t("Academic information"), aFields, a, lock.academic)}

    ${reqs.length ? `<div class="card tw"><h2>Edit request history</h2>
      <table><thead><tr><th>Section</th><th>Reason</th><th>Status</th><th>Requested</th><th>Admin note</th></tr></thead>
      <tbody>${reqs.map(r => `<tr>
        <td>${esc(label(r.section))}</td>
        <td>${esc(r.reason)}</td>
        <td>${badge(r.status)}</td>
        <td>${formatDateTime(r.requested_at)}</td>
        <td>${esc(r.admin_note || "-")}</td>
      </tr>`).join("")}</tbody></table>
    </div>` : ""}

    <div class="card">
      <h2>${esc(t("Language"))}</h2>
      <div class="row mt-xs">
        <button type="button" class="btn sm ${getLang() === "en" ? "p" : ""}" id="lang_en">English</button>
        <button type="button" class="btn sm ${getLang() === "ta" ? "p" : ""}" id="lang_ta">தமிழ் (Tamil)</button>
      </div>
    </div>
  `);

  $("#btn_cp_settings").addEventListener("click", openChangePasswordModal);
  $("#lang_en").addEventListener("click", () => { setLang("en"); renderSettings(shell); });
  $("#lang_ta").addEventListener("click", () => { setLang("ta"); renderSettings(shell); });

  const cancelReqBtn = $("#btn_cancel_pcr");
  if (cancelReqBtn) {
    cancelReqBtn.addEventListener("click", async () => {
      if (!await confirmDialog("Cancel this pending edit request?", { title: "Cancel request", confirmLabel: "Cancel request", danger: true })) return;
      if (await act(() => del(`/api/profile/change-requests/${cancelReqBtn.dataset.id}`), "Request cancelled")) {
        renderSettings(shell);
      }
    });
  }

  document.querySelectorAll("[data-edit-sec]").forEach(btn => {
    btn.addEventListener("click", () => {
      editingSection = btn.dataset.editSec;
      renderSettings(shell);
    });
  });

  document.querySelectorAll("[data-req-sec]").forEach(btn => {
    btn.addEventListener("click", () => openRequestEditModal(btn.dataset.reqSec, () => renderSettings(shell)));
  });

  ["personal", "academic"].forEach(sec => {
    const cancelBtn = document.getElementById(`cancel_${sec}`);
    if (cancelBtn) cancelBtn.addEventListener("click", () => { editingSection = null; renderSettings(shell); });
    const form = document.getElementById(`form_${sec}`);
    if (form) {
      form.addEventListener("submit", async e => {
        e.preventDefault();
        const errEl = document.getElementById(`err_${sec}`);
        errEl.classList.add("hidden");
        const secFields = sec === "personal" ? pFields : aFields;
        const payload = readSectionPayload(secFields, sec);
        try {
          await put(`/api/profile/${sec}`, payload);
          editingSection = null;
          toast(`${label(sec)} profile saved and locked.`);
          renderSettings(shell);
        } catch (err) {
          errEl.textContent = err.message;
          errEl.classList.remove("hidden");
        }
      });
    }
  });
}
