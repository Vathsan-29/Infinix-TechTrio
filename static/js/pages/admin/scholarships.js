/** Admin Scholarships page (server-side search & pagination + modal editor). */
import { get, post, put, del } from "../../api.js";
import { t } from "../../i18n.js";
import { state, CATEGORIES, GENDERS, LEVELS, DOCS, INDIAN_STATES } from "../../state.js";
import { $, esc, money, formatDate, badge, checks, picked, field, val, act, openModal, closeModal, confirmDialog, paginationBar } from "../../ui.js";

export async function renderAdminScholarships(shell) {
  const st = state.adminSchState;
  const qs = new URLSearchParams({ page: String(st.page), per_page: "20" });
  if (st.q) qs.set("q", st.q);
  if (st.active !== "all") qs.set("active", st.active);
  const res = await get("/api/admin/scholarships?" + qs.toString());
  const list = Array.isArray(res) ? res : (res.items || []);

  if (st.sort === "name") list.sort((a, b) => (a.name || "").localeCompare(b.name || ""));
  else if (st.sort === "amount") list.sort((a, b) => (b.amount || 0) - (a.amount || 0));
  else if (st.sort === "deadline") list.sort((a, b) => (a.deadline || "9999-12-31").localeCompare(b.deadline || "9999-12-31"));
  else if (st.sort === "apps") list.sort((a, b) => (b.application_count || 0) - (a.application_count || 0));

  shell("#/admin/scholarships", t("Scholarships"), `
    <div class="spread"><h1>${esc(t("Scholarships"))}</h1><button type="button" class="btn p" data-act="newsch">+ New scholarship</button></div>
    <div class="card"><form id="asch_form" class="filter-bar">
      <label class="sr-only" for="asch_q">Search scholarships</label>
      <input id="asch_q" class="grow" placeholder="Search name or provider" value="${esc(st.q)}">
      <label class="sr-only" for="asch_act">Status filter</label>
      <select id="asch_act" class="w-sm">
        <option value="all" ${st.active === "all" ? "selected" : ""}>All statuses</option>
        <option value="active" ${st.active === "active" ? "selected" : ""}>Active only</option>
        <option value="inactive" ${st.active === "inactive" ? "selected" : ""}>Inactive only</option>
      </select>
      <label class="sr-only" for="asch_sort">Sort</label>
      <select id="asch_sort" class="w-md">
        <option value="newest" ${st.sort === "newest" ? "selected" : ""}>Sort: Newest</option>
        <option value="name" ${st.sort === "name" ? "selected" : ""}>Sort: Name A–Z</option>
        <option value="amount" ${st.sort === "amount" ? "selected" : ""}>Sort: Highest amount</option>
        <option value="deadline" ${st.sort === "deadline" ? "selected" : ""}>Sort: Deadline</option>
        <option value="apps" ${st.sort === "apps" ? "selected" : ""}>Sort: Most applications</option>
      </select>
      <button type="submit" class="btn p">${esc(t("Search"))}</button>
      <button type="button" class="btn" id="asch_reset">${esc(t("Reset"))}</button>
    </form></div>
    <div class="card tw">${list.length ? `<table>
      <thead><tr><th>Name</th><th>Amount</th><th>Deadline</th><th>Applications</th><th>Active</th><th></th></tr></thead>
      <tbody>${list.map(s => `<tr>
        <td><b>${esc(s.name)}</b><div class="muted">${esc(s.provider || "")}</div></td>
        <td>${money(s.amount)}</td>
        <td>${formatDate(s.deadline)}</td>
        <td>${s.application_count || 0}</td>
        <td>${s.is_active ? badge("Active", "ok") : badge("Inactive")}</td>
        <td class="right nowrap">
          <button type="button" class="btn sm" data-act="editsch" data-id="${s.id}">${esc(t("Edit"))}</button>
          ${(s.application_count || 0) > 0
            ? '<span class="badge" title="Has applications; edit and uncheck Active instead">Has apps</span>'
            : `<button type="button" class="btn sm bad" data-act="delsch" data-id="${s.id}">${esc(t("Delete"))}</button>`}
        </td>
      </tr>`).join("")}</tbody></table>
      ${paginationBar({ page: res.page || 1, total_pages: res.total_pages || 1, total: res.total ?? list.length, actName: "aschpage" })}`
      : '<div class="empty">No scholarships match your filters.</div>'}</div>
  `);

  const sync = () => {
    st.q = val("asch_q");
    st.active = $("#asch_act").value;
    st.sort = $("#asch_sort").value;
    st.page = 1;
    renderAdminScholarships(shell);
  };
  $("#asch_form").addEventListener("submit", e => { e.preventDefault(); sync(); });
  $("#asch_act").addEventListener("change", sync);
  $("#asch_sort").addEventListener("change", sync);
  $("#asch_reset").addEventListener("click", () => {
    Object.assign(st, { q: "", active: "all", sort: "newest", page: 1 });
    renderAdminScholarships(shell);
  });
}

export async function openScholarshipFormModal(id, onSaved) {
  let s = { is_active: 1 }, c = {}, docs = [];
  if (id) {
    const all = await get("/api/admin/scholarships");
    s = all.find(x => x.id == id) || s;
    [c, docs] = await Promise.all([
      get(`/api/admin/scholarships/${id}/criteria`),
      get(`/api/admin/scholarships/${id}/required-documents`),
    ]);
  }
  const sp = l => (l || "").split(",").map(x => x.trim()).filter(Boolean);
  openModal(`
    <div class="spread">
      <h2 id="modal-title">${id ? "Edit" : "New"} scholarship</h2>
      <button type="button" class="btn sm" data-act="closemodal">${esc(t("Close"))}</button>
    </div>
    <form id="schform">
      <div class="form2">
        ${field("s_name", "Name *", s.name)}
        ${field("s_prov", "Provider", s.provider)}
        ${field("s_amt", "Amount (₹)", s.amount, "number", 'min="0" step="any"')}
        ${field("s_dl", "Deadline", s.deadline, "date")}
      </div>
      <div class="field"><label for="s_desc">Description</label><textarea id="s_desc" rows="2">${esc(s.description || "")}</textarea></div>
      <label class="chk"><input type="checkbox" id="s_act" ${s.is_active ? "checked" : ""}>Active (visible to students)</label>
      <h3 class="mt-md">Eligibility criteria <span class="muted">(leave blank for no restriction)</span></h3>
      <div class="form2">
        ${field("c_pct", "Minimum percentage", c.min_percentage, "number", 'min="0" max="100" step="0.01"')}
        ${field("c_inc", "Maximum family income (₹)", c.max_family_income, "number", 'min="0" step="any"')}
        ${field("c_amin", "Minimum age", c.min_age, "number", 'min="0"')}
        ${field("c_amax", "Maximum age", c.max_age, "number", 'min="0"')}
      </div>
      <label>Categories</label>${checks("c_cat", CATEGORIES, sp(c.allowed_categories))}
      <label>Genders</label>${checks("c_gen", GENDERS, sp(c.allowed_genders))}
      <label>Education levels</label>${checks("c_lvl", LEVELS, sp(c.allowed_levels))}
      <label>Allowed states (leave unchecked for all states)</label>
      <details class="mt-xs"><summary class="btn sm">Choose states (${sp(c.allowed_states).length || "All"})</summary>${checks("c_states", INDIAN_STATES, sp(c.allowed_states))}</details>
      <label class="chk mt-xs"><input type="checkbox" id="c_dis" ${c.requires_disability ? "checked" : ""}>Only for students with disability</label>
      <h3 class="mt-sm">Required documents</h3>${checks("c_docs", DOCS, docs)}
      <div class="row mt-md">
        <button type="submit" class="btn p">Save scholarship</button>
        <button type="button" class="btn" data-act="closemodal">${esc(t("Cancel"))}</button>
      </div>
    </form>
  `, true, id ? "Edit scholarship" : "New scholarship");

  $("#schform").addEventListener("submit", async e => {
    e.preventDefault();
    const body = {
      name: val("s_name"), provider: val("s_prov"), amount: val("s_amt"),
      deadline: val("s_dl"), description: $("#s_desc").value, is_active: $("#s_act").checked,
    };
    const r = await act(async () => {
      let sid = id;
      if (id) await put("/api/admin/scholarships/" + id, body);
      else sid = (await post("/api/admin/scholarships", body)).id;
      await put(`/api/admin/scholarships/${sid}/criteria`, {
        min_percentage: val("c_pct"), max_family_income: val("c_inc"),
        min_age: val("c_amin"), max_age: val("c_amax"),
        allowed_categories: picked("c_cat"), allowed_genders: picked("c_gen"),
        allowed_levels: picked("c_lvl"), allowed_states: picked("c_states"),
        requires_disability: $("#c_dis").checked,
      });
      await put(`/api/admin/scholarships/${sid}/required-documents`, { doc_types: picked("c_docs") });
      return sid;
    }, "Scholarship saved");
    if (r) { closeModal(); if (onSaved) onSaved(); }
  });
}

export async function deleteAdminScholarship(id, onDone) {
  if (!await confirmDialog("Delete this scholarship?", { title: "Delete scholarship", confirmLabel: "Delete", danger: true })) return;
  if (await act(() => del("/api/admin/scholarships/" + id), "Scholarship deleted")) onDone();
}
