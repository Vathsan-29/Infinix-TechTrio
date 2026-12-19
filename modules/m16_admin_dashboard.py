"""Module 16: Dashboard (formerly Admin Dashboard; R1–R4 applied)."""
from datetime import timedelta
from flask import Blueprint, jsonify, render_template_string
from common.auth_utils import admin_required, page_admin_required
from common.db import get_db
from common.time_utils import today_ist

bp = Blueprint("dashboard", __name__)
STATUSES = ["Submitted", "Under Review", "Approved", "Rejected", "Withdrawn"]


def collect_stats():
    db = get_db()
    counts = {r["status"]: r["n"] for r in db.execute(
        "SELECT status, COUNT(*) n FROM applications GROUP BY status")}
    by_status = {s: counts.get(s, 0) for s in STATUSES}
    per_scholarship = db.execute(
        """SELECT s.name, COUNT(a.id) AS n,
                  COALESCE(SUM(CASE WHEN a.status='Approved' THEN s.amount ELSE 0 END), 0) AS approved_amount
           FROM scholarships s
           LEFT JOIN applications a ON a.scholarship_id=s.id GROUP BY s.id ORDER BY n DESC, s.name""").fetchall()
    doc_counts = {r["status"]: r["n"] for r in db.execute(
        "SELECT status, COUNT(*) n FROM documents GROUP BY status")}
    documents_by_status = {s: doc_counts.get(s, 0) for s in ("Pending", "Verified", "Rejected")}
    approved_total = db.execute(
        """SELECT COALESCE(SUM(s.amount),0) FROM applications a JOIN scholarships s ON s.id=a.scholarship_id
           WHERE a.status='Approved'""").fetchone()[0]
    decided = by_status["Approved"] + by_status["Rejected"]
    today = today_ist()
    closing = db.execute(
        "SELECT name, deadline FROM scholarships WHERE is_active=1 AND deadline>=? AND deadline<=? ORDER BY deadline",
        (today.isoformat(), (today + timedelta(days=14)).isoformat())).fetchall()
    one = lambda q: db.execute(q).fetchone()[0]
    pending_profile_reqs = one("SELECT COUNT(*) FROM profile_change_requests WHERE status='Pending'")
    return {
        "totals": {
            "students": one("SELECT COUNT(*) FROM users WHERE role='student'"),
            "admins": one("SELECT COUNT(*) FROM users WHERE role='admin'"),
            "active_scholarships": one("SELECT COUNT(*) FROM scholarships WHERE is_active=1"),
            "applications": sum(by_status.values()),
            "amount_approved": approved_total,
        },
        "applications_by_status": by_status,
        "documents_by_status": documents_by_status,
        "approval_rate_percent": round(by_status["Approved"] / decided * 100, 1) if decided else None,
        "applications_per_scholarship": [
            {"scholarship": r["name"], "applications": r["n"], "approved_amount": r["approved_amount"]}
            for r in per_scholarship
        ],
        "pending_work": {
            "documents_to_verify": documents_by_status["Pending"],
            "applications_to_review": by_status["Submitted"],
            "applications_awaiting_decision": by_status["Under Review"],
            "profile_requests_pending": pending_profile_reqs,
        },
        "closing_soon": [{"scholarship": r["name"], "deadline": r["deadline"]} for r in closing],
    }


@bp.get("/api/admin/dashboard")
@admin_required
def dashboard_json():
    return jsonify(collect_stats())


PAGE = """
<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Dashboard - Fund MyFuture</title>
<link rel="stylesheet" href="/static/style.css">
</head><body class="legacy-page">
<div class="legacy-wrap">
  <div class="spread">
    <h1>Dashboard</h1>
    <div class="row">
      <a class="btn sm" href="/app#/admin">Open Portal</a>
      <form method="post" action="/logout"><button class="btn sm" type="submit">Log out</button></form>
    </div>
  </div>
  <div class="grid g3">
    <div class="card stat"><b>{{ d.totals.students }}</b><span>Students</span></div>
    <div class="card stat s-ok"><b>{{ d.totals.active_scholarships }}</b><span>Active scholarships</span></div>
    <div class="card stat"><b>{{ d.totals.applications }}</b><span>Applications</span></div>
    <div class="card stat s-ok"><b>&#8377;{{ "{:,.0f}".format(d.totals.amount_approved) }}</b><span>Amount approved</span></div>
    <div class="card stat s-warn"><b>{{ d.pending_work.documents_to_verify }}</b><span>Documents to verify</span></div>
    <div class="card stat s-ok"><b>{{ d.approval_rate_percent if d.approval_rate_percent is not none else "-" }}{% if d.approval_rate_percent is not none %}%{% endif %}</b><span>Approval rate</span></div>
  </div>
  <div class="card"><h2>Applications by status</h2>
    <table>{% for k, v in d.applications_by_status.items() %}<tr><td>{{ k }}</td><td>{{ v }}</td></tr>{% endfor %}</table>
  </div>
  <div class="card"><h2>Applications per scholarship</h2>
    <table>{% for r in d.applications_per_scholarship %}<tr><td>{{ r.scholarship }}</td><td>{{ r.applications }}</td></tr>{% endfor %}</table>
  </div>
  <div class="card"><h2>Closing within 14 days</h2>
    <table>{% for r in d.closing_soon %}<tr><td>{{ r.scholarship }}</td><td>{{ r.deadline }}</td></tr>
    {% else %}<tr><td>None</td></tr>{% endfor %}</table>
  </div>
</div>
</body></html>
"""


@bp.get("/admin/dashboard")
@page_admin_required
def dashboard_page():
    return render_template_string(PAGE, d=collect_stats())
