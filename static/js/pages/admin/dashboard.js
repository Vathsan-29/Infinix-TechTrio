/** Admin Dashboard page (R1–R4: titled "Dashboard", no Students/Logs buttons, no "Open all documents", no Audit log entries tile/count). */
import { get } from "../../api.js";
import { t } from "../../i18n.js";
import { esc, money, formatDate, badge, setProgressWidths } from "../../ui.js";

function renderDonutChart(entries) {
  const total = entries.reduce((s, e) => s + e.value, 0);
  if (!total) return '<div class="empty">No applications yet.</div>';
  const r = 54, cx = 70, cy = 70, circ = 2 * Math.PI * r;
  let offset = 0;
  const circles = entries.filter(e => e.value > 0).map(e => {
    const len = (e.value / total) * circ;
    const el = `<circle cx="${cx}" cy="${cy}" r="${r}" fill="none" stroke="${e.color}" stroke-width="22" stroke-dasharray="${len.toFixed(2)} ${(circ - len).toFixed(2)}" stroke-dashoffset="${(-offset).toFixed(2)}" transform="rotate(-90 ${cx} ${cy})"></circle>`;
    offset += len;
    return el;
  }).join("");
  return `<div class="chart-wrap">
    <svg width="140" height="140" viewBox="0 0 140 140" aria-label="Applications breakdown">
      <circle cx="${cx}" cy="${cy}" r="${r}" fill="none" stroke="#dfeafb" stroke-width="22"></circle>
      ${circles}
      <text x="${cx}" y="${cy - 2}" text-anchor="middle" font-size="20" font-weight="700" fill="#07366B">${total}</text>
      <text x="${cx}" y="${cy + 15}" text-anchor="middle" font-size="11" fill="#587091">Total</text>
    </svg>
    <div class="legend">${entries.map(e => `
      <div class="legend-row">
        <span><span class="dot dot-${esc(e.cls)}"></span>${esc(t(e.label))}</span>
        <b>${e.value} (${Math.round(e.value / total * 100)}%)</b>
      </div>`).join("")}</div>
  </div>`;
}

export async function renderAdminDashboard(shell) {
  const d = await get("/api/admin/dashboard");
  const t0 = d.totals;
  const pw = d.pending_work;
  const max = Math.max(1, ...d.applications_per_scholarship.map(x => x.applications));
  const docStats = d.documents_by_status || { Pending: pw.documents_to_verify, Verified: 0, Rejected: 0 };
  const docTotal = Math.max(1, docStats.Pending + docStats.Verified + docStats.Rejected);

  const statusChart = renderDonutChart([
    { label: "Submitted", value: d.applications_by_status.Submitted || 0, color: "#07366B", cls: "submitted" },
    { label: "Under Review", value: d.applications_by_status["Under Review"] || 0, color: "#F5A900", cls: "review" },
    { label: "Approved", value: d.applications_by_status.Approved || 0, color: "#10B981", cls: "approved" },
    { label: "Rejected", value: d.applications_by_status.Rejected || 0, color: "#b4233a", cls: "rejected" },
    { label: "Withdrawn", value: d.applications_by_status.Withdrawn || 0, color: "#587091", cls: "withdrawn" },
  ]);

  shell("#/admin", t("Dashboard"), `
    <h1>${esc(t("Dashboard"))}</h1>
    <div class="grid g4 mt-sm">${[
      ["Students", t0.students, ""],
      ["Admins", t0.admins ?? 1, ""],
      ["Active scholarships", t0.active_scholarships, "s-ok"],
      ["Applications", t0.applications, ""],
      ["Amount approved", money(t0.amount_approved), "s-ok"],
      ["Approval rate", d.approval_rate_percent == null ? "-" : d.approval_rate_percent + "%", "s-ok"],
      ["Documents to verify", pw.documents_to_verify, "s-warn"],
      ["Profile requests pending", pw.profile_requests_pending ?? 0, pw.profile_requests_pending ? "s-warn" : ""],
    ].map(([k, v, cls]) => `<div class="card stat ${cls}"><b>${v}</b><span>${esc(k)}</span></div>`).join("")}</div>
    ${pw.documents_to_verify || pw.applications_to_review || pw.profile_requests_pending
      ? `<div class="alert a-warn">Waiting for you: <a href="#/admin/documents">${pw.documents_to_verify} document(s)</a> · <a href="#/admin/applications">${pw.applications_to_review} new + ${pw.applications_awaiting_decision} under review</a>${pw.profile_requests_pending ? ` · <a href="#/admin/profile-requests">${pw.profile_requests_pending} profile request(s)</a>` : ""}</div>`
      : ""}
    <div class="grid g2">
      <div class="card"><h2>Application Status Breakdown</h2>${statusChart}</div>
      <div class="card"><h2>Document Verification Pipeline</h2>
        ${[
          ["Verified", docStats.Verified || 0, "ok"],
          ["Pending", docStats.Pending || 0, "warn"],
          ["Rejected", docStats.Rejected || 0, "bad"],
        ].map(([lbl, cnt, cls]) => `<div class="pipe-row">
          <div class="spread"><span>${badge(lbl)}</span><b>${cnt}</b></div>
          <div class="bar ${cls} mt-xs"><i data-width="${(cnt / docTotal) * 100}"></i></div>
        </div>`).join("")}
      </div>
    </div>
    <div class="grid g2 mt-md">
      <div class="card"><h2>Applications &amp; Funding per Scholarship</h2>${d.applications_per_scholarship.map(r => `<div class="pipe-row">
        <div class="spread"><span>${esc(r.scholarship)}</span><span><b>${r.applications}</b> apps · <span class="muted">${money(r.approved_amount || 0)} approved</span></span></div>
        <div class="bar mt-xs"><i data-width="${(r.applications / max) * 100}"></i></div></div>`).join("") || '<p class="muted">No scholarships.</p>'}</div>
      <div class="card"><h2>Closing within 14 days</h2>${d.closing_soon.length ? d.closing_soon.map(c => `<div class="spread pipe-row"><span>${esc(c.scholarship)}</span><span class="badge b-warn">${formatDate(c.deadline)}</span></div>`).join("") : '<p class="muted">None.</p>'}</div>
    </div>
  `);
  setProgressWidths();
}
