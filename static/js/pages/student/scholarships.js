/** Student Browse Scholarships & Scholarship Detail pages (BUG-6 partial re-render, BUG-7 server days_left, BUG-8 inactive applied access). */
import { get } from "../../api.js";
import { t } from "../../i18n.js";
import { state } from "../../state.js";
import { $, esc, money, label, formatDate, badge, bookmarkBtn, reasonsList, fixBox, ico, val, setProgressWidths } from "../../ui.js";

function renderSchTable(allItems) {
  const s = state.schState;
  let items = allItems.slice();
  if (s.q) {
    const ql = s.q.toLowerCase();
    items = items.filter(x =>
      (x.name || "").toLowerCase().includes(ql) ||
      (x.provider || "").toLowerCase().includes(ql) ||
      (x.description || "").toLowerCase().includes(ql)
    );
  }
  if (s.eligibleOnly) items = items.filter(x => x.match.eligible);
  if (s.savedOnly) items = items.filter(x => state.bookmarkSet.has(x.id));
  if (s.closingSoon) items = items.filter(x => x.days_left !== null && x.days_left <= 14);
  if (s.minAmount !== "") {
    const minA = Number(s.minAmount);
    if (!Number.isNaN(minA)) items = items.filter(x => (x.amount || 0) >= minA);
  }
  items.sort((a, b) => {
    if (s.sort === "amount_desc") return (b.amount || 0) - (a.amount || 0);
    if (s.sort === "amount_asc") return (a.amount || 0) - (b.amount || 0);
    if (s.sort === "deadline") return (a.deadline || "9999-12-31").localeCompare(b.deadline || "9999-12-31");
    if (s.sort === "name") return (a.name || "").localeCompare(b.name || "");
    if (Boolean(b.match.eligible) !== Boolean(a.match.eligible)) return b.match.eligible ? 1 : -1;
    if ((b.match.score || 0) !== (a.match.score || 0)) return (b.match.score || 0) - (a.match.score || 0);
    return (a.deadline || "9999-12-31").localeCompare(b.deadline || "9999-12-31");
  });

  const wrap = $("#sch_table_wrap");
  if (!wrap) return;
  if (!items.length) {
    wrap.innerHTML = '<div class="empty">No scholarships match your filters.</div>';
    return;
  }
  const rows = items.map(x => {
    const a = x.match;
    const fixes = !a.eligible && a.fixes && a.fixes.length
      ? `<div class="muted hint-line">${esc(a.fixes[0])}${a.fixes.length > 1 ? ` (+${a.fixes.length - 1} more)` : ""}</div>` : "";
    return `<tr>
      <td><a href="#/scholarship/${x.id}"><b>${esc(x.name)}</b></a><div class="muted">${esc(x.provider || "")}</div>${fixes}</td>
      <td><b>${money(x.amount)}</b></td>
      <td>${formatDate(x.deadline)}${x.days_left !== null && x.days_left <= 14 ? `<div>${badge(`${x.days_left}d left`, "warn")}</div>` : ""}</td>
      <td>${a.application_status ? badge(a.application_status) : badge(a.status || "unknown", a.status)}${a.eligible && !a.application_status ? ` <span class="score">${a.score}%</span>` : ""}${a.can_reapply ? ' <span class="badge b-info">1 re-apply left</span>' : ""}</td>
      <td class="right nowrap">${bookmarkBtn(x.id)} <a class="btn sm p" href="#/scholarship/${x.id}">View</a></td>
    </tr>`;
  }).join("");
  wrap.innerHTML = `<table><thead><tr><th>Scholarship &amp; Eligibility Hint</th><th>Amount</th><th>Deadline</th><th>Your status</th><th></th></tr></thead><tbody>${rows}</tbody></table>`;
}

export async function renderScholarships(shell) {
  const [list, all] = await Promise.all([get("/api/scholarships"), get("/api/matching/all")]);
  const matchMap = {};
  all.forEach(a => { matchMap[a.scholarship_id] = a; });
  const merged = list.map(s => ({ ...s, match: matchMap[s.id] || {}, days_left: s.days_left ?? (matchMap[s.id]?.days_left ?? null) }));
  const st = state.schState;

  shell("#/scholarships", t("Scholarships"), `
    <div class="spread">
      <h1>${esc(t("Browse scholarships"))}</h1>
      <a class="btn sm" href="#/what-if">${ico("sim")} What-If Simulator</a>
    </div>
    <div class="card">
      <form id="sform" class="filter-bar">
        <label class="sr-only" for="q">Search scholarships</label>
        <input id="q" class="grow" placeholder="Search by name, provider or description" value="${esc(st.q)}">
        <label class="sr-only" for="s_minamt">Minimum amount</label>
        <input id="s_minamt" class="w-sm" type="number" min="0" placeholder="Min ₹ amount" value="${esc(st.minAmount)}">
        <label class="sr-only" for="s_sort">Sort</label>
        <select id="s_sort" class="w-md">
          <option value="score" ${st.sort === "score" ? "selected" : ""}>Sort: Best match</option>
          <option value="amount_desc" ${st.sort === "amount_desc" ? "selected" : ""}>Sort: Amount high → low</option>
          <option value="amount_asc" ${st.sort === "amount_asc" ? "selected" : ""}>Sort: Amount low → high</option>
          <option value="deadline" ${st.sort === "deadline" ? "selected" : ""}>Sort: Nearest deadline</option>
          <option value="name" ${st.sort === "name" ? "selected" : ""}>Sort: Name A–Z</option>
        </select>
        <button type="submit" class="btn p">${esc(t("Search"))}</button>
        <button type="button" class="btn" id="s_reset">${esc(t("Reset"))}</button>
      </form>
      <div class="row mt-xs">
        <label class="chk"><input type="checkbox" id="f_elig" ${st.eligibleOnly ? "checked" : ""}>Eligible only</label>
        <label class="chk"><input type="checkbox" id="f_saved" ${st.savedOnly ? "checked" : ""}>Saved only (<span id="saved_cnt">${state.bookmarkSet.size}</span>)</label>
        <label class="chk"><input type="checkbox" id="f_soon" ${st.closingSoon ? "checked" : ""}>Closing within 14 days</label>
      </div>
    </div>
    <div class="card tw" id="sch_table_wrap"></div>
  `);

  renderSchTable(merged);

  // BUG-6 & BUG-14: filter client-side without refetching or losing scroll/focus
  const syncAndDraw = () => {
    st.q = val("q");
    st.minAmount = val("s_minamt");
    st.sort = $("#s_sort").value;
    st.eligibleOnly = $("#f_elig").checked;
    st.savedOnly = $("#f_saved").checked;
    st.closingSoon = $("#f_soon").checked;
    renderSchTable(merged);
  };
  $("#sform").addEventListener("submit", e => { e.preventDefault(); syncAndDraw(); });
  ["#s_sort", "#f_elig", "#f_saved", "#f_soon"].forEach(sel => $(sel).addEventListener("change", syncAndDraw));
  $("#s_reset").addEventListener("click", () => {
    Object.assign(st, { q: "", sort: "score", eligibleOnly: false, savedOnly: false, closingSoon: false, minAmount: "" });
    $("#q").value = "";
    $("#s_minamt").value = "";
    $("#s_sort").value = "score";
    $("#f_elig").checked = false;
    $("#f_saved").checked = false;
    $("#f_soon").checked = false;
    renderSchTable(merged);
  });
}

export async function renderScholarshipDetail(shell, id) {
  const [d, chk, rd, cl] = await Promise.all([
    get("/api/scholarships/" + id),
    get("/api/eligibility/check/" + id),
    get("/api/applications/" + id + "/readiness"),
    get("/api/documents/checklist/" + id),
  ]);
  const s = d.scholarship, c = d.criteria;
  const crit = c ? [
    c.min_percentage != null && `Minimum ${c.min_percentage}% marks`,
    c.max_family_income != null && `Family income up to ${money(c.max_family_income)}`,
    (c.min_age != null || c.max_age != null) && `Age ${c.min_age ?? "any"} to ${c.max_age ?? "any"}`,
    c.allowed_categories && `Category: ${c.allowed_categories.split(",").join(", ")}`,
    c.allowed_genders && `Gender: ${c.allowed_genders}`,
    c.allowed_levels && `Level: ${c.allowed_levels.split(",").join(", ")}`,
    c.allowed_states && `State: ${c.allowed_states}`,
    c.requires_disability && "Only for students with disability",
  ].filter(Boolean) : [];

  let applyBlock = "";
  if (rd.already_applied) {
    const msg = rd.reapply_used && rd.application_status === "Withdrawn"
      ? "You withdrew this application and have already used your 1 re-apply chance."
      : `Application status: <b>${esc(rd.application_status || "Submitted")}</b>.`;
    applyBlock = `<div class="alert a-info">${msg} <a href="#/applications">Track it</a></div>`;
  } else if (rd.can_submit) {
    const banner = rd.can_reapply
      ? `<div class="alert a-warn">You previously withdrew this application. You have <b>1 final chance to re-apply</b>.</div>`
      : `<div class="alert a-ok">You are ready to apply.</div>`;
    applyBlock = `${banner}<button type="button" class="btn p" data-act="apply" data-id="${id}">${rd.can_reapply ? "Re-apply (1 chance left)" : "Submit application"}</button>`;
  } else {
    applyBlock = `<div class="alert a-warn">You can't submit yet.</div>
      ${reasonsList(!rd.open || !rd.eligible ? rd.reasons : [])}
      ${rd.missing_documents.length ? reasonsList(rd.missing_documents.map(x => "Upload/replace: " + label(x))) : ""}
      <button type="button" class="btn" disabled>${rd.can_reapply ? "Re-apply (1 chance left)" : "Submit application"}</button>`;
  }

  shell("#/scholarships", s.name, `
    <a href="#/scholarships" class="muted">&larr; All scholarships</a>
    ${!s.is_active ? `<div class="alert a-warn mt-sm">This scholarship is no longer active. Shown read-only because you have an application on file.</div>` : ""}
    <div class="card mt-sm">
      <div class="spread">
        <div><h1>${esc(s.name)}</h1><div class="muted">${esc(s.provider || "")}</div></div>
        <div class="right">
          <div class="row row-end">${s.is_active ? bookmarkBtn(id) : ""}<div class="sch-detail-amt">${money(s.amount)}</div></div>
          <div class="muted">Deadline ${formatDate(s.deadline)}${rd.days_left != null ? ` (${rd.days_left} days left)` : ""}</div>
        </div>
      </div>
      <p>${esc(s.description || "")}</p>
    </div>
    <div class="grid g2">
      <div class="card"><h2>Eligibility criteria</h2>${crit.length ? `<ul class="reasons">${crit.map(x => `<li>${esc(x)}</li>`).join("")}</ul>` : "<p class='muted'>Open to all students.</p>"}</div>
      <div class="card"><h2>Your eligibility ${badge(chk.status, chk.status)}</h2>
        ${chk.eligible ? `<div class="muted">Match score</div><div class="bar ok mt-xs"><i data-width="${chk.score}"></i></div><b>${chk.score}%</b>` : ""}
        ${reasonsList(chk.reasons)}
        ${!chk.eligible ? fixBox(chk.fixes) : ""}
        ${chk.status === "incomplete_profile" ? '<p class="mt-xs"><a class="btn sm p" href="#/settings">Complete your profile in Settings</a></p>' : ""}
      </div>
    </div>
    <div class="card"><h2>Required documents</h2>${cl.length ? `<table><thead><tr><th>Document</th><th>Status</th><th></th></tr></thead><tbody>${cl.map(i => `<tr>
      <td>${esc(label(i.doc_type))}</td>
      <td>${badge(i.uploaded ? i.status : "Missing")}${i.remarks ? `<div class="muted">${esc(i.remarks)}</div>` : ""}</td>
      <td class="right">${!i.uploaded || i.status === "Rejected" ? '<a class="btn sm p" href="#/documents">Upload</a>' : ""}</td></tr>`).join("")}</tbody></table>` : '<p class="muted">No documents required.</p>'}</div>
    <div class="card"><h2>Apply</h2>${applyBlock}</div>
  `);
  setProgressWidths();
}
