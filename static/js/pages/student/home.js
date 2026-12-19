/** Student Home / Recommended Scholarships page. */
import { get } from "../../api.js";
import { t } from "../../i18n.js";
import { state } from "../../state.js";
import { esc, money, label, formatDate, badge, bookmarkBtn, fixBox, ico, setProgressWidths } from "../../ui.js";

export async function renderHome(shell, sort = "match") {
  const [rec, sum, docs, allMatches] = await Promise.all([
    get("/api/matching/recommendations"),
    get("/api/applications/summary"),
    get("/api/recommendations"),
    get("/api/matching/all"),
  ]);
  const by = sum.by_status || {};
  const list = [...docs].sort((a, b) =>
    sort === "amount" ? (b.amount || 0) - (a.amount || 0)
      : sort === "deadline" ? (a.days_left ?? 9e9) - (b.days_left ?? 9e9)
        : b.match_score - a.match_score
  );
  const total = docs.reduce((acc, d) => acc + (+d.amount || 0), 0);
  const comp = rec.completeness || { percent: 0, filled: 0, total: 0, missing_fields: [] };

  // Reuse server-computed IST days_left (BUG-7)
  const closingSoon = allMatches
    .filter(m => m.deadline && (!m.application_status || m.application_status === "Withdrawn") && m.days_left != null && m.days_left >= 0 && m.days_left <= 14)
    .sort((a, b) => a.days_left - b.days_left);

  const deadlineStrip = closingSoon.length ? `
    <div class="deadline-strip">
      <div class="spread"><b>${ico("clock")} ${esc(t("Closing soon — apply before deadline"))}</b><span class="muted">${closingSoon.length} scholarship${closingSoon.length === 1 ? "" : "s"}</span></div>
      <div class="deadline-list">${closingSoon.map(c => `
        <div class="deadline-pill">
          <div class="spread"><b>${esc(c.name)}</b><span class="badge b-bad">${c.days_left === 0 ? "Today!" : `${c.days_left}d left`}</span></div>
          <div class="muted">${money(c.amount)} · ${formatDate(c.deadline)}</div>
          <div class="row mt-xs">
            ${c.eligible ? badge("Eligible", "ok") : badge("Check fixes", "warn")}
            <a class="btn sm p" href="#/scholarship/${c.scholarship_id}">View</a>
          </div>
        </div>`).join("")}
      </div>
    </div>` : "";

  const cards = list.map(s => {
    const dc = s.days_left != null && s.days_left < 0 ? "late" : s.closing_soon ? "soon" : "";
    return `<article class="card sch ${s.closing_soon ? "soon" : ""}">
      <div class="sch-top">
        <div class="amt">${money(s.amount)}<small>per award</small></div>
        <div class="row">${bookmarkBtn(s.scholarship_id)}<div class="ring" data-ring="${+s.match_score || 0}" role="img" aria-label="${s.match_score}% match"><b>${s.match_score}%</b></div></div>
      </div>
      <h3>${esc(s.name)}</h3>
      <div class="muted">${esc(s.provider || "")}</div>
      <div class="dl ${dc}"><i></i>Closes ${formatDate(s.deadline)}${s.days_left != null ? ` &middot; <b>${s.days_left} days left</b>` : ""}</div>
      <div class="chips mt-xs">${(s.required_docs || []).map(d => `<span class="chip">${esc(label(d))}</span>`).join("") || '<span class="muted">No documents required</span>'}</div>
      <div class="foot"><span class="muted">${(s.required_docs || []).length} document${(s.required_docs || []).length === 1 ? "" : "s"} needed</span><a class="btn p sm" href="#/scholarship/${s.scholarship_id}">View and apply</a></div>
    </article>`;
  }).join("");

  const savedList = allMatches.filter(m => state.bookmarkSet.has(m.scholarship_id));
  const savedSection = savedList.length ? `<div class="card mt-lg">
    <div class="spread"><h2>${ico("star")} Saved scholarships (${savedList.length})</h2><a href="#/scholarships" class="muted">Manage in Browse</a></div>
    <div class="grid g2">${savedList.map(s => `<div class="mini-card">
      <div class="spread"><b><a href="#/scholarship/${s.scholarship_id}">${esc(s.name)}</a></b>${bookmarkBtn(s.scholarship_id)}</div>
      <div class="muted">${money(s.amount)} · Deadline ${formatDate(s.deadline)} · ${s.application_status ? badge(s.application_status) : badge(s.status, s.status)}</div>
    </div>`).join("")}</div></div>` : "";

  const need = rec.needs_profile_info.length ? `<div class="card mt-lg"><h2>Complete your profile to unlock ${rec.needs_profile_info.length} more</h2>
    ${rec.needs_profile_info.map(n => `<div class="list-row"><b><a href="#/scholarship/${n.scholarship_id}">${esc(n.name)}</a></b>${fixBox(n.fixes)}</div>`).join("")}</div>` : "";

  const tab = (k, lbl) => `<button type="button" role="tab" aria-selected="${sort === k}" class="seg-btn ${sort === k ? "on" : ""}" data-act="sortrec" data-id="${k}">${esc(lbl)}</button>`;

  shell("#/home", t("Recommended"), `
    <div class="hero">
      <div>
        <h1>Hello, ${esc(state.user.name.split(" ")[0])}</h1>
        <p>${docs.length} of ${rec.total_open_scholarships} open scholarship${rec.total_open_scholarships === 1 ? "" : "s"} match your profile. Start with the highest match.</p>
        <div class="mt-sm"><a class="btn hero-btn sm" href="#/what-if">${ico("sim")} Try What-If Simulator</a></div>
      </div>
      <div class="big">${money(total)}<small>available across your matches</small></div>
    </div>
    <div class="card">
      <div class="spread">
        <div><b>${esc(t("Profile completeness"))}: ${comp.percent}%</b> <span class="muted">(${comp.filled}/${comp.total} required fields)</span></div>
        <a class="btn sm ${comp.percent < 100 ? "p" : ""}" href="#/settings">${comp.percent < 100 ? "Complete in Settings" : "View profile"}</a>
      </div>
      <div class="bar ${comp.percent === 100 ? "ok" : "warn"} mt-xs"><i data-width="${comp.percent}"></i></div>
      ${comp.missing_fields.length ? `<div class="muted">Missing: <b>${comp.missing_fields.map(esc).join(", ")}</b></div>` : `<div class="muted">All required profile fields are filled.</div>`}
    </div>
    ${deadlineStrip}
    <div class="grid g4">${[
      ["Total", sum.total, ""],
      ["In progress", (by["Submitted"] || 0) + (by["Under Review"] || 0), "s-warn"],
      ["Approved", by["Approved"] || 0, "s-ok"],
      ["Rejected", by["Rejected"] || 0, "s-bad"],
    ].map(([k, v, c]) => `<div class="card stat ${c}"><b>${v}</b><span>${esc(k)} applications</span></div>`).join("")}</div>
    <div class="sec"><h2>${esc(t("Recommended for you"))}</h2><div class="seg" role="tablist" aria-label="Sort recommendations">${tab("match", "Best match")}${tab("amount", "Highest amount")}${tab("deadline", "Closing soon")}</div></div>
    ${docs.length ? `<div class="grid gc">${cards}</div>` : `<div class="card empty">No new matches right now. Update your profile in <a href="#/settings">Settings</a> or try the <a href="#/what-if">What-If Simulator</a>.</div>`}
    ${savedSection}
    ${need}
  `);
  setProgressWidths();
}
