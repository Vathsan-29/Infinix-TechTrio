/** Student What-If Eligibility Simulator (BUG-5: step="any" on wi_inc). */
import { get, post } from "../../api.js";
import { t } from "../../i18n.js";
import { CATEGORIES, GENDERS, LEVELS, INDIAN_STATES } from "../../state.js";
import { $, esc, money, formatDate, badge, opts, field, val, fixBox, act } from "../../ui.js";

function calcAge(dob) {
  if (!dob) return "";
  const [y, m, d] = String(dob).split("-").map(Number);
  if (!y || !m || !d) return "";
  const now = new Date();
  let age = now.getFullYear() - y;
  if (now.getMonth() + 1 < m || (now.getMonth() + 1 === m && now.getDate() < d)) age -= 1;
  return age;
}

export async function renderWhatIf(shell) {
  const [p, a] = await Promise.all([get("/api/profile/personal"), get("/api/profile/academic")]);
  shell("#/what-if", t("What-If"), `
    <h1>${esc(t("What-If Eligibility Checker"))}</h1>
    <p class="muted">Test hypothetical changes to your marks, family income, category or education level without changing your saved profile.</p>
    <div class="card">
      <form id="wiForm">
        <div class="form2">
          <div class="field">
            <label for="wi_pct">Percentage / Marks (%): <b id="wi_pct_lbl">${esc(a.percentage ?? 75)}%</b></label>
            <input id="wi_pct_range" type="range" min="0" max="100" step="0.5" value="${esc(a.percentage ?? 75)}">
            <input id="wi_pct" type="number" min="0" max="100" step="any" value="${esc(a.percentage ?? "")}">
          </div>
          <div class="field">
            <label for="wi_inc">Annual family income (₹)</label>
            <input id="wi_inc" type="number" min="0" step="any" value="${esc(p.family_income ?? "")}">
          </div>
          <div class="field"><label for="wi_lvl">Education level</label><select id="wi_lvl">${opts(LEVELS, a.education_level, "Keep current")}</select></div>
          <div class="field"><label for="wi_cat">Category</label><select id="wi_cat">${opts(CATEGORIES, p.category, "Keep current")}</select></div>
          <div class="field"><label for="wi_gen">Gender</label><select id="wi_gen">${opts(GENDERS, p.gender, "Keep current")}</select></div>
          ${field("wi_age", "Age (years)", calcAge(p.dob), "number", 'min="5" max="80"')}
          <div class="field"><label for="wi_state">State / UT</label><select id="wi_state">${opts(INDIAN_STATES, p.state, "Keep current")}</select></div>
          <div class="field field-bottom"><label class="chk"><input type="checkbox" id="wi_dis" ${p.has_disability ? "checked" : ""}>Has disability</label></div>
        </div>
        <div class="row mt-md">
          <button type="submit" class="btn p">Run What-If Check</button>
          <button type="button" class="btn" id="wi_reset">Reset to my saved profile</button>
        </div>
      </form>
    </div>
    <div id="wi_out"></div>
  `);

  const runSim = async () => {
    const body = {
      percentage: val("wi_pct"),
      family_income: val("wi_inc"),
      education_level: val("wi_lvl"),
      category: val("wi_cat"),
      gender: val("wi_gen"),
      age: val("wi_age"),
      state: val("wi_state"),
      has_disability: $("#wi_dis").checked,
    };
    const r = await act(() => post("/api/matching/what-if", body));
    if (!r) return;
    $("#wi_out").innerHTML = `
      <div class="grid g4 mb-md">
        <div class="card stat"><b>${r.current_eligible_count}</b><span>Currently eligible</span></div>
        <div class="card stat"><b>${r.simulated_eligible_count}</b><span>Simulated eligible</span></div>
        <div class="card stat s-ok"><b class="txt-ok">+${r.newly_unlocked.length}</b><span>Newly unlocked</span></div>
        <div class="card stat s-bad"><b class="txt-bad">-${r.lost_eligibility.length}</b><span>Would lose</span></div>
      </div>
      ${r.newly_unlocked.length ? `<div class="card"><h2>Newly Unlocked Scholarships (${r.newly_unlocked.length})</h2>
        <div class="grid g2">${r.newly_unlocked.map(x => `<div class="mini-card mini-ok">
          <div class="spread"><b><a href="#/scholarship/${x.scholarship_id}">${esc(x.name)}</a></b><span class="score">${x.after_score}%</span></div>
          <div class="muted">${esc(x.provider || "")} · ${money(x.amount)} · Deadline ${formatDate(x.deadline)}</div>
        </div>`).join("")}</div></div>` : ""}
      <div class="card tw"><h2>All Open Scholarships Comparison</h2>
        <table><thead><tr><th>Scholarship</th><th>Amount</th><th>Change</th><th>Simulated Status</th><th>Score / Fixes</th></tr></thead><tbody>
        ${r.results.map(x => `<tr>
          <td><a href="#/scholarship/${x.scholarship_id}"><b>${esc(x.name)}</b></a><div class="muted">${esc(x.provider || "")}</div></td>
          <td>${money(x.amount)}</td>
          <td>${x.delta === "unlocked" ? badge("Unlocked", "unlocked") : x.delta === "lost" ? badge("Lost", "lost") : '<span class="muted">No change</span>'}</td>
          <td>${badge(x.after_status, x.after_status)}</td>
          <td>${x.after_eligible ? `<span class="score">${x.after_score}%</span>` : fixBox(x.fixes)}</td>
        </tr>`).join("")}</tbody></table>
      </div>`;
  };

  $("#wi_pct_range").addEventListener("input", () => {
    $("#wi_pct").value = $("#wi_pct_range").value;
    $("#wi_pct_lbl").textContent = `${$("#wi_pct_range").value}%`;
  });
  $("#wi_pct").addEventListener("input", () => {
    if ($("#wi_pct").value !== "") {
      $("#wi_pct_range").value = $("#wi_pct").value;
      $("#wi_pct_lbl").textContent = `${$("#wi_pct").value}%`;
    }
  });
  $("#wiForm").addEventListener("submit", e => { e.preventDefault(); runSim(); });
  $("#wi_reset").addEventListener("click", () => renderWhatIf(shell));
  runSim();
}
