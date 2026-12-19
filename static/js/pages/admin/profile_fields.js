/** Admin Profile Requirements page (Phase 7 / R5: toggle required/optional, reorder, add custom fields, deactivate with criteria guards). */
import { get, post, put, del } from "../../api.js";
import { t } from "../../i18n.js";
import { $, esc, label, badge, field, val, act, toast, openModal, closeModal, confirmDialog } from "../../ui.js";

function openAddFieldModal(onSaved) {
  openModal(`
    <div class="spread">
      <h2 id="modal-title">Add custom profile field</h2>
      <button type="button" class="btn sm" data-act="closemodal">${esc(t("Close"))}</button>
    </div>
    <p class="muted">Custom fields are collected from students and displayed to admins. They do not change eligibility rules in v1.</p>
    <form id="pfForm" class="mt-sm">
      <div class="form2">
        ${field("pf_key", "Field key (lowercase_snake_case) *", "", "text", 'placeholder="e.g. bank_ifsc"')}
        ${field("pf_label", "Label *", "", "text", 'placeholder="e.g. Bank IFSC Code"')}
        <div class="field"><label for="pf_sec">Section</label><select id="pf_sec"><option value="personal">Personal</option><option value="academic">Academic</option></select></div>
        <div class="field"><label for="pf_type">Input type</label><select id="pf_type">
          <option value="text">Text</option><option value="number">Number</option><option value="date">Date</option>
          <option value="select">Select dropdown</option><option value="checkbox">Checkbox</option>
        </select></div>
        ${field("pf_order", "Sort order", "100", "number")}
        ${field("pf_help", "Help text (optional)", "")}
      </div>
      <div id="pf_opts_wrap" class="field hidden">
        <label for="pf_opts">Dropdown options (comma separated) *</label>
        <input id="pf_opts" type="text" placeholder="e.g. Option A, Option B, Option C">
      </div>
      <label class="chk mt-xs"><input type="checkbox" id="pf_req">Required for profile completeness</label>
      <div id="pf_err" class="alert a-bad hidden mt-sm" role="alert"></div>
      <div class="row mt-md">
        <button type="submit" class="btn p">Create field</button>
        <button type="button" class="btn" data-act="closemodal">${esc(t("Cancel"))}</button>
      </div>
    </form>
  `, false, "Add custom profile field");

  $("#pf_type").addEventListener("change", () => {
    $("#pf_opts_wrap").classList.toggle("hidden", $("#pf_type").value !== "select");
  });

  $("#pfForm").addEventListener("submit", async e => {
    e.preventDefault();
    const errEl = $("#pf_err");
    errEl.classList.add("hidden");
    try {
      await post("/api/admin/profile-fields", {
        key: val("pf_key"),
        label: val("pf_label"),
        section: $("#pf_sec").value,
        type: $("#pf_type").value,
        options: $("#pf_type").value === "select" ? val("pf_opts") : null,
        sort_order: Number(val("pf_order") || 100),
        help_text: val("pf_help"),
        is_required: $("#pf_req").checked,
      });
      closeModal();
      toast("Custom field created");
      onSaved();
    } catch (err) {
      errEl.textContent = err.message;
      errEl.classList.remove("hidden");
    }
  });
}

export async function renderAdminProfileFields(shell) {
  const fields = await get("/api/admin/profile-fields");
  shell("#/admin/profile-fields", t("Profile Requirements"), `
    <div class="spread">
      <div>
        <h1>${esc(t("Profile Requirements"))}</h1>
        <p class="muted">Configure which profile fields students must fill. Fields referenced by scholarship eligibility criteria cannot be made optional or inactive.</p>
      </div>
      <button type="button" class="btn p" id="btn_add_pf">+ Add custom field</button>
    </div>
    <div class="card tw"><table>
      <thead><tr><th>Order</th><th>Field</th><th>Section</th><th>Type</th><th>Criteria Guard</th><th>Required</th><th>Active</th><th></th></tr></thead>
      <tbody>${fields.map(f => {
        const lockedByCriteria = (f.used_by_criteria || []).length > 0;
        return `<tr>
          <td><input class="w-xs order-inp" type="number" data-order-id="${f.id}" value="${f.sort_order}" aria-label="Sort order for ${esc(f.label)}"></td>
          <td><b>${esc(f.label)}</b><div class="muted"><code>${esc(f.key)}</code>${f.is_core ? " · Core" : " · Custom"}</div></td>
          <td>${esc(label(f.section))}</td>
          <td>${esc(label(f.type))}</td>
          <td>${lockedByCriteria ? `<span class="badge b-warn" title="${esc(f.used_by_criteria.join(", "))}">Used by ${f.used_by_criteria.length} scholarship(s)</span>` : '<span class="muted">Editable</span>'}</td>
          <td><input type="checkbox" data-toggle-req="${f.id}" ${f.is_required ? "checked" : ""} aria-label="Required: ${esc(f.label)}"></td>
          <td><input type="checkbox" data-toggle-act="${f.id}" ${f.is_active ? "checked" : ""} aria-label="Active: ${esc(f.label)}"></td>
          <td class="right nowrap">
            ${!f.is_core ? `<button type="button" class="btn sm bad" data-del-pf="${f.id}">${f.stored_value_count > 0 ? "Deactivate" : esc(t("Delete"))}</button>` : ""}
          </td>
        </tr>`;
      }).join("")}</tbody>
    </table></div>
  `);

  $("#btn_add_pf").addEventListener("click", () => openAddFieldModal(() => renderAdminProfileFields(shell)));

  document.querySelectorAll("[data-toggle-req]").forEach(chk => {
    chk.addEventListener("change", async () => {
      const ok = await act(() => put(`/api/admin/profile-fields/${chk.dataset.toggleReq}`, { is_required: chk.checked }), "Field requirement updated");
      if (!ok) renderAdminProfileFields(shell);
    });
  });
  document.querySelectorAll("[data-toggle-act]").forEach(chk => {
    chk.addEventListener("change", async () => {
      const ok = await act(() => put(`/api/admin/profile-fields/${chk.dataset.toggleAct}`, { is_active: chk.checked }), "Field visibility updated");
      if (!ok) renderAdminProfileFields(shell);
    });
  });
  document.querySelectorAll("[data-order-id]").forEach(inp => {
    inp.addEventListener("change", async () => {
      await act(() => put(`/api/admin/profile-fields/${inp.dataset.orderId}`, { sort_order: Number(inp.value) }), "Order saved");
      renderAdminProfileFields(shell);
    });
  });
  document.querySelectorAll("[data-del-pf]").forEach(btn => {
    btn.addEventListener("click", async () => {
      if (!await confirmDialog("Remove this custom field? (Fields with stored student values are deactivated instead of deleted.)", { title: "Remove field", confirmLabel: "Confirm", danger: true })) return;
      const r = await act(() => del(`/api/admin/profile-fields/${btn.dataset.delPf}`));
      if (r) { toast(r.message); renderAdminProfileFields(shell); }
    });
  });
}
