"""Module 15: Application Approval (admin)
Batched serialization (BUG-14), auto-check problems in sheet (BUG-2),
override warnings when approving ineligible/closed scholarships (BUG-10),
IST CSV headers (BUG-4), custom profile fields (Phase 7), pagination (Phase 9)."""
import csv
import io
from flask import Blueprint, request, jsonify, Response
from common.auth_utils import admin_required, current_user_id
from common.constants import APPLICATION_STATUSES
from common.db import get_db
from common.eligibility import check_scholarship, load_profile
from common.logger import log_event, notify_user
from common.pagination import wants_pagination, paginate_list
from common.profile_config import BUILT_IN_KEYS, list_profile_fields, load_custom_values
from common.workflow import change_status, TransitionError, document_checklist, approval_blockers
from modules.m12_document_verification import auto_check

bp = Blueprint("approval", __name__, url_prefix="/api/approval")

_SELECT = (
    "SELECT a.*, s.name AS scholarship, s.amount, s.is_active AS sch_active, s.deadline AS sch_deadline, "
    "u.name AS student_name, u.email AS student_email "
    "FROM applications a JOIN scholarships s ON s.id=a.scholarship_id JOIN users u ON u.id=a.user_id"
)


def _csv_safe(v):
    s = "" if v is None else str(v)
    if s and s[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + s
    return s


def _batch_serialize(db, rows):
    """BUG-14: Serialize application rows in a constant number of queries (no N+1)."""
    if not rows:
        return []
    user_ids = sorted({r["user_id"] for r in rows})
    sch_ids = sorted({r["scholarship_id"] for r in rows})
    u_ph = ",".join("?" for _ in user_ids)
    s_ph = ",".join("?" for _ in sch_ids)

    personal = {
        r["user_id"]: dict(r)
        for r in db.execute(f"SELECT * FROM personal_info WHERE user_id IN ({u_ph})", user_ids).fetchall()
    }
    academic = {
        r["user_id"]: dict(r)
        for r in db.execute(f"SELECT * FROM academic_info WHERE user_id IN ({u_ph})", user_ids).fetchall()
    }
    req_docs = {}
    for r in db.execute(
        f"SELECT scholarship_id, doc_type FROM scholarship_documents WHERE scholarship_id IN ({s_ph}) ORDER BY doc_type",
        sch_ids,
    ).fetchall():
        req_docs.setdefault(r["scholarship_id"], []).append(r["doc_type"])
    stu_docs = {}
    for r in db.execute(
        f"SELECT * FROM documents WHERE user_id IN ({u_ph})",
        user_ids,
    ).fetchall():
        stu_docs[(r["user_id"], r["doc_type"])] = r

    out = []
    for a in rows:
        p = personal.get(a["user_id"], {})
        ac = academic.get(a["user_id"], {})
        details = []
        docs = {}
        for dt in req_docs.get(a["scholarship_id"], []):
            doc = stu_docs.get((a["user_id"], dt))
            if doc:
                details.append({
                    "doc_type": dt,
                    "uploaded": True,
                    "document_id": doc["id"],
                    "filename": doc["original_name"],
                    "mime_type": doc["mime_type"],
                    "status": doc["status"],
                    "remarks": doc["remarks"] or "",
                    "auto_check_problems": auto_check(doc),
                })
                docs[dt] = doc["status"]
            else:
                details.append({
                    "doc_type": dt,
                    "uploaded": False,
                    "document_id": None,
                    "filename": None,
                    "mime_type": None,
                    "status": "Missing",
                    "remarks": "",
                    "auto_check_problems": [],
                })
                docs[dt] = "Missing"
        out.append({
            "application_id": a["id"],
            "scholarship_id": a["scholarship_id"],
            "status": a["status"],
            "match_score": a["match_score"],
            "reapply_count": a["reapply_count"] if "reapply_count" in a.keys() else 0,
            "scholarship": a["scholarship"],
            "amount": a["amount"],
            "remarks": a["remarks"] or "",
            "student": {
                "id": a["user_id"],
                "name": a["student_name"],
                "email": a["student_email"],
                "percentage": ac.get("percentage"),
                "family_income": p.get("family_income"),
                "category": p.get("category"),
            },
            "documents": docs,
            "document_details": details,
            "all_documents_verified": all(v == "Verified" for v in docs.values()),
            "submitted_at": a["submitted_at"],
            "last_updated": a["updated_at"],
        })
    return out


def serialize(db, a):
    return _batch_serialize(db, [a])[0]


def doc_status_for(db, a):
    return {i["doc_type"]: i["status"] or "Missing" for i in document_checklist(db, a["user_id"], a["scholarship_id"])}


def _approval_warnings(ev):
    warnings = []
    if not ev.get("open"):
        warnings.append("Scholarship is currently closed or inactive.")
    if not ev.get("eligible"):
        warnings.append("Student no longer meets eligibility criteria: " + "; ".join(ev.get("reasons", [])))
    return warnings


def _filtered_rows(db, status, q, scholarship_id, sort="score"):
    sql = _SELECT + " WHERE 1=1"
    params = []
    if status != "All":
        sql += " AND a.status=?"
        params.append(status)
    if scholarship_id:
        sql += " AND a.scholarship_id=?"
        params.append(int(scholarship_id))
    if q:
        sql += " AND (u.name LIKE ? OR u.email LIKE ? OR s.name LIKE ?)"
        params.extend([f"%{q}%"] * 3)
    order_map = {
        "score": "a.match_score DESC, a.submitted_at",
        "amount": "s.amount IS NULL, s.amount DESC, a.submitted_at",
        "newest": "a.submitted_at DESC, a.id DESC",
        "oldest": "a.submitted_at ASC, a.id ASC",
    }
    sql += " ORDER BY " + order_map.get(sort, order_map["score"])
    return db.execute(sql, params).fetchall()


@bp.get("/queue")
@admin_required
def queue():
    status = request.args.get("status", "Submitted")
    if status != "All" and status not in APPLICATION_STATUSES:
        return jsonify(error=f"status must be All or one of {list(APPLICATION_STATUSES)}"), 400
    q = (request.args.get("q") or "").strip()
    sid = (request.args.get("scholarship_id") or "").strip()
    sort = (request.args.get("sort") or "score").strip()
    db = get_db()
    rows = _filtered_rows(db, status, q, sid if sid.isdigit() else None, sort=sort)
    items = _batch_serialize(db, rows)
    return jsonify(paginate_list(items) if wants_pagination() else items)


@bp.get("/export")
@admin_required
def export_csv():
    status = request.args.get("status", "All")
    if status != "All" and status not in APPLICATION_STATUSES:
        return jsonify(error=f"status must be All or one of {list(APPLICATION_STATUSES)}"), 400
    q = (request.args.get("q") or "").strip()
    sid = (request.args.get("scholarship_id") or "").strip()
    db = get_db()
    rows = _filtered_rows(db, status, q, sid if sid.isdigit() else None)
    items = _batch_serialize(db, rows)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow([
        "Application ID", "Student Name", "Student Email", "Category", "Percentage", "Family Income",
        "Scholarship", "Amount", "Match Score", "Status", "All Docs Verified", "Remarks",
        "Submitted At (IST)", "Last Updated (IST)",
    ])
    for item in items:
        st = item["student"]
        w.writerow([
            item["application_id"], _csv_safe(st["name"]), _csv_safe(st["email"]),
            _csv_safe(st.get("category") or ""), st.get("percentage") if st.get("percentage") is not None else "",
            st.get("family_income") if st.get("family_income") is not None else "",
            _csv_safe(item["scholarship"]), item["amount"] if item["amount"] is not None else "",
            item["match_score"], item["status"], "Yes" if item["all_documents_verified"] else "No",
            _csv_safe(item["remarks"]), item["submitted_at"] or "", item["last_updated"] or "",
        ])
    log_event(db, "applications_exported", "application", None,
              f"Exported {len(items)} applications (status={status})", commit=True)
    return Response(
        buf.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": 'attachment; filename="applications_report.csv"'},
    )


@bp.get("/<int:app_id>")
@admin_required
def detail(app_id):
    db = get_db()
    a = db.execute(_SELECT + " WHERE a.id=?", (app_id,)).fetchone()
    if a is None:
        return jsonify(error="Application not found"), 404
    p, ac = load_profile(db, a["user_id"])
    s = db.execute("SELECT * FROM scholarships WHERE id=?", (a["scholarship_id"],)).fetchone()
    c = db.execute("SELECT * FROM eligibility_criteria WHERE scholarship_id=?", (s["id"],)).fetchone()
    ev = check_scholarship(s, c, p, ac)
    warnings = _approval_warnings(ev)
    hist = db.execute("SELECT status, note, changed_by, changed_at FROM status_history "
                      "WHERE application_id=? ORDER BY id", (app_id,)).fetchall()
    blockers = approval_blockers(document_checklist(db, a["user_id"], a["scholarship_id"]))

    # Phase 5: indicate if profile was updated after submission
    changed_after = False
    if a["submitted_at"]:
        changed_after = bool(db.execute(
            """SELECT 1 FROM activity_logs
               WHERE user_id=? AND action IN ('personal_profile_updated','academic_profile_updated')
               AND created_at > ? LIMIT 1""",
            (a["user_id"], a["submitted_at"]),
        ).fetchone())

    # Phase 7: include custom field values
    raw_custom = load_custom_values(db, a["user_id"])
    custom_defs = [f for f in list_profile_fields(db, active_only=False) if f["key"] not in BUILT_IN_KEYS]
    custom_list = [
        {"key": f["key"], "label": f["label"], "section": f["section"], "value": raw_custom.get(f["key"], "")}
        for f in custom_defs if f["key"] in raw_custom and raw_custom.get(f["key"]) not in (None, "")
    ]

    return jsonify(
        **serialize(db, a),
        personal_info=p,
        academic_info=ac,
        custom_fields=custom_list,
        profile_changed_after_submit=changed_after,
        eligibility={"eligible": ev["eligible"], "open": ev["open"], "reasons": ev["reasons"]},
        approval_warnings=warnings,
        approval_blockers=blockers,
        history=[dict(h) for h in hist],
    )


@bp.post("/<int:app_id>/review")
@admin_required
def start_review(app_id):
    db = get_db()
    a = db.execute(_SELECT + " WHERE a.id=?", (app_id,)).fetchone()
    if a is None:
        return jsonify(error="Application not found"), 404
    if a["status"] != "Submitted":
        return jsonify(error=f"Only 'Submitted' applications can move to review (now '{a['status']}')"), 400
    try:
        change_status(db, app_id, "Under Review", note="Admin started review", by=current_user_id())
    except TransitionError as e:
        db.rollback()
        return jsonify(error=str(e)), 400
    log_event(db, "application_review_started", "application", app_id,
              f"Started review for '{a['scholarship']}' (student #{a['user_id']})")
    notify_user(db, a["user_id"], "application_under_review",
                f"Application under review: {a['scholarship']}",
                "An administrator has started reviewing your application.", "#/applications")
    db.commit()
    return jsonify(message="Application is now under review", status="Under Review")


@bp.post("/<int:app_id>/decide")
@admin_required
def decide(app_id):
    """Body: {"decision": "approve" | "reject", "remarks": "...", "override_reason": "..."}"""
    d = request.get_json(silent=True) or {}
    decision = (d.get("decision") or "").lower()
    remarks = (d.get("remarks") or "").strip()
    override_reason = (d.get("override_reason") or "").strip()
    db = get_db()
    a = db.execute(_SELECT + " WHERE a.id=?", (app_id,)).fetchone()
    if a is None:
        return jsonify(error="Application not found"), 404
    if a["status"] in ("Approved", "Rejected"):
        return jsonify(error=f"Already {a['status'].lower()}; decision is final"), 400
    if a["status"] not in ("Submitted", "Under Review"):
        return jsonify(error=f"Cannot decide an application in status '{a['status']}'"), 400

    if decision == "approve":
        docs = doc_status_for(db, a)
        not_ok = {k: v for k, v in docs.items() if v != "Verified"}
        if not_ok:
            return jsonify(
                error="All required documents must be verified first",
                documents_pending=not_ok,
                blockers=approval_blockers(document_checklist(db, a["user_id"], a["scholarship_id"])),
            ), 400
        # BUG-10: Warn & require override_reason if student ineligible or scholarship closed/inactive
        p, ac = load_profile(db, a["user_id"])
        s = db.execute("SELECT * FROM scholarships WHERE id=?", (a["scholarship_id"],)).fetchone()
        c = db.execute("SELECT * FROM eligibility_criteria WHERE scholarship_id=?", (s["id"],)).fetchone()
        ev = check_scholarship(s, c, p, ac)
        warnings = _approval_warnings(ev)
        if warnings and not override_reason:
            return jsonify(
                error="Override reason is required to approve this application: " + " ".join(warnings),
                warnings=warnings,
                override_required=True,
            ), 400
        new = "Approved"
        note = remarks or "Approved by admin"
        if warnings and override_reason:
            note = f"{note} [Override: {override_reason}]"
    elif decision == "reject":
        if not remarks:
            return jsonify(error="A reason is required to reject an application"), 400
        new, note = "Rejected", remarks
    else:
        return jsonify(error="decision must be 'approve' or 'reject'"), 400

    try:
        change_status(db, app_id, new, note=note, by=current_user_id(), remarks=remarks)
    except TransitionError as e:
        db.rollback()
        return jsonify(error=str(e)), 409

    log_details = f"{new} '{a['scholarship']}' for student #{a['user_id']}"
    if remarks:
        log_details += f" ({remarks})"
    if decision == "approve" and override_reason:
        log_details += f" [override_reason: {override_reason}]"
    log_event(db, f"application_{new.lower()}", "application", app_id, log_details)
    notify_user(
        db, a["user_id"], f"application_{new.lower()}",
        f"Application {new}: {a['scholarship']}",
        f"Your application was {new.lower()}." + (f" Remarks: {remarks}" if remarks else ""),
        "#/applications",
    )
    db.commit()
    a = db.execute(_SELECT + " WHERE a.id=?", (app_id,)).fetchone()
    return jsonify(message=f"Application {new.lower()}", application=serialize(db, a))
