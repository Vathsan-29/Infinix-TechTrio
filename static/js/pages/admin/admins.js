/** Admin Accounts page with live password policy checklist (Phase 4). */
import { get, post } from "../../api.js";
import { t } from "../../i18n.js";
import { state } from "../../state.js";
import { $, esc, formatDate, formatDateTime, field, val, toast, openModal, closeModal, passwordFieldHtml, bindPasswordChecklist } from "../../ui.js";

export async function renderAdminAdmins(shell) {
  const admins = await get("/api/admin/admins");
  shell("#/admin/admins", t("Admins"), `
    <div class="spread">
      <h1>${esc(t("Admins"))} (${admins.length})</h1>
      <button type="button" class="btn p" id="btn_new_admin">+ Create admin</button>
    </div>
    <div class="card tw"><table>
      <thead><tr><th>Name</th><th>Email</th><th>Created</th><th>Last Sign-in</th><th>Total Actions</th></tr></thead>
      <tbody>${admins.map(a => `<tr>
        <td><b>${esc(a.name)}</b>${a.id === state.user.id ? ' <span class="badge b-info">You</span>' : ""}</td>
        <td>${esc(a.email)}</td>
        <td>${formatDate(a.created_at)}</td>
        <td>${a.last_login ? formatDateTime(a.last_login) : "-"}</td>
        <td>${a.actions_count}</td>
      </tr>`).join("")}</tbody>
    </table></div>
  `);

  $("#btn_new_admin").addEventListener("click", () => {
    openModal(`
      <div class="spread">
        <h2 id="modal-title">Create new admin account</h2>
        <button type="button" class="btn sm" data-act="closemodal">${esc(t("Close"))}</button>
      </div>
      <form id="naForm" novalidate>
        ${field("na_name", "Full name", "")}
        ${field("na_email", "Email", "", "email")}
        ${passwordFieldHtml("na_pw", "Password", { showChecklist: true })}
        ${passwordFieldHtml("na_pw2", "Confirm password", { showChecklist: false })}
        <div id="na_err" class="alert a-bad hidden mt-sm" role="alert"></div>
        <div class="row mt-md">
          <button type="submit" class="btn p">Create admin</button>
          <button type="button" class="btn" data-act="closemodal">${esc(t("Cancel"))}</button>
        </div>
      </form>
    `, false, "Create new admin account");
    bindPasswordChecklist("na_pw");
    $("#naForm").addEventListener("submit", async e => {
      e.preventDefault();
      const box = $("#na_err");
      box.classList.add("hidden");
      try {
        if ($("#na_pw").value !== $("#na_pw2").value) throw new Error("Passwords do not match");
        await post("/api/admin/admins", { name: val("na_name"), email: val("na_email"), password: $("#na_pw").value });
        closeModal();
        toast("Admin account created");
        renderAdminAdmins(shell);
      } catch (err) {
        box.textContent = err.message;
        box.classList.remove("hidden");
      }
    });
  });
}
