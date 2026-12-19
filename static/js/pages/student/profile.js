/** Student Profile page — READ-ONLY (Phase 5 / R10: NO direct Edit button here; edits live in Settings). */
import { get } from "../../api.js";
import { t } from "../../i18n.js";
import { state } from "../../state.js";
import { esc, money, formatDate, badge, ico, setProgressWidths } from "../../ui.js";

function renderFieldKv(f, personal, academic, customValues) {
  const src = f.section === "personal" ? personal : academic;
  const raw = f.key in src ? src[f.key] : customValues[f.key];
  let display = "-";
  if (f.type === "checkbox") {
    display = raw === 1 || raw === "1" || raw === true ? "Yes" : "No";
  } else if (f.key === "family_income" && raw != null && raw !== "") {
    display = money(raw);
  } else if (f.key === "percentage" && raw != null && raw !== "") {
    display = `${raw}%`;
  } else if (f.type === "date" && raw) {
    display = formatDate(raw);
  } else if (raw != null && raw !== "") {
    display = esc(raw);
  }
  return `<div class="kv"><div class="k">${esc(f.label)}${f.is_required ? " *" : ""}</div><div class="v">${display}</div></div>`;
}

export async function renderProfile(shell) {
  const [p, a, rec, fields, lock] = await Promise.all([
    get("/api/profile/personal"),
    get("/api/profile/academic"),
    get("/api/matching/recommendations"),
    get("/api/profile/fields"),
    get("/api/profile/lock-status"),
  ]);
  const comp = rec.completeness || { percent: 0, filled: 0, total: 0, missing_fields: [] };
  const custom = { ...(p.custom_fields || {}), ...(a.custom_fields || {}) };
  const pFields = fields.filter(f => f.section === "personal");
  const aFields = fields.filter(f => f.section === "academic");

  const lockChip = sec => sec.locked && !sec.can_edit
    ? `<span class="badge b-warn">${ico("lock")} ${esc(t("Locked"))}</span>`
    : sec.locked && sec.can_edit
      ? `<span class="badge b-ok">${esc(t("Unlocked"))} (48h window)</span>`
      : `<span class="badge b-info">Not saved yet</span>`;

  shell("#/profile", t("Profile"), `
    <div class="spread">
      <div>
        <h1>${esc(t("My profile"))}</h1>
        <p class="muted">Read-only summary of your saved profile. To edit or request an edit, open Settings.</p>
      </div>
      <a class="btn sm p" href="#/settings">${ico("settings")} Manage in Settings</a>
    </div>
    <div class="card">
      <div class="spread"><b>${esc(t("Profile completeness"))}: ${comp.percent}%</b><span class="muted">${comp.filled} of ${comp.total} required fields filled</span></div>
      <div class="bar ${comp.percent === 100 ? "ok" : "warn"} mt-xs"><i data-width="${comp.percent}"></i></div>
      ${comp.missing_fields.length ? `<div class="muted">Missing required fields: <b>${comp.missing_fields.map(esc).join(", ")}</b></div>` : '<div class="muted">Profile ready for accurate scholarship matching!</div>'}
    </div>
    <div class="card">
      <div class="spread mb-sm"><h2>${esc(t("Personal information"))}</h2>${lockChip(lock.personal)}</div>
      <div class="kv-grid">${pFields.map(f => renderFieldKv(f, p, a, custom)).join("")}</div>
    </div>
    <div class="card">
      <div class="spread mb-sm"><h2>${esc(t("Academic information"))}</h2>${lockChip(lock.academic)}</div>
      <div class="kv-grid">${aFields.map(f => renderFieldKv(f, p, a, custom)).join("")}</div>
    </div>
  `);
  setProgressWidths();
}
