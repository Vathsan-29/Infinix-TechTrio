"""Module 17: Notifications, Bookmarks, Admin User/Student Management & Activity Logs."""
import csv
import io
import re
import sqlite3
from flask import Blueprint, request, jsonify, Response
from werkzeug.security import generate_password_hash
from common.auth_utils import login_required, admin_required, current_user_id, validate_password
from common.db import get_db
from common.eligibility import load_profile
from common.logger import log_event
from common.pagination import wants_pagination, paginate_list
from common.profile_config import (
    BUILT_IN_KEYS,
    compute_completeness_dynamic,
    list_profile_fields,
    load_custom_values,
    load_custom_values_batch,
)
from common.time_utils import now_ist

bp = Blueprint("extras", __name__)
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _csv_safe(v):
    s = "" if v is None else str(v)
    if s and s[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + s
    return s


# ---- Notifications (student/user) -------------------------------------------------------
@bp.get("/api/notifications")
@login_required
def list_notifications():
    uid = current_user_id()
    db = get_db()
    rows = db.execute(
        "SELECT id, type, title, message, link, is_read, created_at "
        "FROM notifications WHERE user_id=? ORDER BY id DESC LIMIT 50",
        (uid,),
    ).fetchall()
    unread = db.execute(
        "SELECT COUNT(*) FROM notifications WHERE user_id=? AND is_read=0", (uid,)
    ).fetchone()[0]
    return jsonify(unread_count=unread, notifications=[dict(r) for r in rows])


@bp.post("/api/notifications/<int:nid>/read")
@login_required
def mark_read(nid):
    db = get_db()
    cur = db.execute("UPDATE notifications SET is_read=1 WHERE id=? AND user_id=?", (nid, current_user_id()))
    db.commit()
    if cur.rowcount == 0:
        return jsonify(error="Notification not found"), 404
    return jsonify(message="Marked as read")


@bp.post("/api/notifications/read-all")
@login_required
def mark_all_read():
    db = get_db()
    db.execute("UPDATE notifications SET is_read=1 WHERE user_id=? AND is_read=0", (current_user_id(),))
    db.commit()
    return jsonify(message="All notifications marked as read")


# ---- Bookmarks / Saved Scholarships -----------------------------------------------------
@bp.get("/api/bookmarks")
@login_required
def list_bookmarks():
    rows = get_db().execute(
        "SELECT scholarship_id, created_at FROM bookmarks WHERE user_id=? ORDER BY created_at DESC",
        (current_user_id(),),
    ).fetchall()
    return jsonify([dict(r) for r in rows])


@bp.post("/api/bookmarks/<int:sid>")
@login_required
def add_bookmark(sid):
    uid = current_user_id()
    db = get_db()
    if not db.execute("SELECT 1 FROM scholarships WHERE id=? AND is_active=1", (sid,)).fetchone():
        return jsonify(error="Scholarship not found"), 404
    db.execute(
        "INSERT OR IGNORE INTO bookmarks(user_id, scholarship_id, created_at) VALUES (?,?,?)",
        (uid, sid, now_ist()),
    )
    log_event(db, "scholarship_bookmarked", "scholarship", sid, "Bookmarked scholarship", commit=True)
    return jsonify(message="Saved to bookmarks", scholarship_id=sid), 201


@bp.delete("/api/bookmarks/<int:sid>")
@login_required
def remove_bookmark(sid):
    uid = current_user_id()
    db = get_db()
    db.execute("DELETE FROM bookmarks WHERE user_id=? AND scholarship_id=?", (uid, sid))
    log_event(db, "scholarship_unbookmarked", "scholarship", sid, "Removed bookmark", commit=True)
    return jsonify(message="Removed from bookmarks", scholarship_id=sid)


# ---- Admin: Students Management (batched, no N+1) --------------------------------------
@bp.get("/api/admin/students")
@admin_required
def admin_list_students():
    q = (request.args.get("q") or "").strip()
    sort = (request.args.get("sort") or "newest").strip()
    db = get_db()
    sql = """
        SELECT u.id, u.name, u.email, u.email_verified, u.created_at,
               p.full_name, p.dob, p.gender, p.category, p.phone, p.pincode,
               p.address, p.state, p.family_income, p.has_disability,
               a.education_level, a.institution, a.course, a.current_year, a.percentage,
               (SELECT COUNT(*) FROM applications ap WHERE ap.user_id=u.id) AS application_count,
               (SELECT COUNT(*) FROM documents d WHERE d.user_id=u.id) AS document_count,
               (SELECT COUNT(*) FROM documents d WHERE d.user_id=u.id AND d.status='Verified') AS verified_docs
        FROM users u
        LEFT JOIN personal_info p ON p.user_id=u.id
        LEFT JOIN academic_info a ON a.user_id=u.id
        WHERE u.role='student'
    """
    params = []
    if q:
        sql += " AND (u.name LIKE ? OR u.email LIKE ? OR p.state LIKE ? OR p.category LIKE ?)"
        params.extend([f"%{q}%"] * 4)
    sql += " ORDER BY u.id DESC"
    rows = db.execute(sql, params).fetchall()
    custom_map = load_custom_values_batch(db, [r["id"] for r in rows])
    out = []
    for r in rows:
        p = {k: r[k] for k in ("full_name", "dob", "gender", "category", "phone", "pincode", "address", "state", "family_income", "has_disability")}
        ac = {k: r[k] for k in ("education_level", "institution", "course", "current_year", "percentage")}
        comp = compute_completeness_dynamic(db, p, ac, custom_map.get(r["id"], {}))
        out.append({
            "id": r["id"], "name": r["name"], "email": r["email"],
            "email_verified": bool(r["email_verified"]),
            "created_at": r["created_at"],
            "category": r["category"], "state": r["state"], "family_income": r["family_income"],
            "education_level": r["education_level"], "percentage": r["percentage"],
            "application_count": r["application_count"],
            "document_count": r["document_count"],
            "verified_docs": r["verified_docs"],
            "profile_percent": comp["percent"],
        })
    if sort == "name":
        out.sort(key=lambda x: (x["name"] or "").lower())
    elif sort == "pct":
        out.sort(key=lambda x: -x["profile_percent"])
    elif sort == "apps":
        out.sort(key=lambda x: -x["application_count"])
    return jsonify(paginate_list(out) if wants_pagination() else out)


@bp.get("/api/admin/students/<int:student_id>")
@admin_required
def admin_student_detail(student_id):
    db = get_db()
    u = db.execute(
        "SELECT id, name, email, role, email_verified, email_verified_at, "
        "personal_locked, academic_locked, created_at "
        "FROM users WHERE id=? AND role='student'",
        (student_id,),
    ).fetchone()
    if u is None:
        return jsonify(error="Student not found"), 404
    # SEC-5: audit log admin viewing student detail
    log_event(db, "student_viewed", "user", student_id, f"Admin viewed student #{student_id}", commit=True)

    p, ac = load_profile(db, student_id)
    raw_custom = load_custom_values(db, student_id)
    custom_defs = [f for f in list_profile_fields(db, active_only=False) if f["key"] not in BUILT_IN_KEYS]
    custom_list = [
        {"key": f["key"], "label": f["label"], "section": f["section"], "value": raw_custom.get(f["key"], "")}
        for f in custom_defs if f["key"] in raw_custom and raw_custom.get(f["key"]) not in (None, "")
    ]
    comp = compute_completeness_dynamic(db, p, ac, raw_custom)
    docs = db.execute(
        "SELECT id, doc_type, original_name AS filename, status, remarks, uploaded_at, reviewed_at "
        "FROM documents WHERE user_id=? ORDER BY doc_type",
        (student_id,),
    ).fetchall()
    apps = db.execute(
        """SELECT a.id AS application_id, s.name AS scholarship, s.amount, a.status,
                  a.match_score, a.submitted_at, a.updated_at, a.remarks, a.reapply_count
           FROM applications a JOIN scholarships s ON s.id=a.scholarship_id
           WHERE a.user_id=? ORDER BY a.updated_at DESC""",
        (student_id,),
    ).fetchall()
    logs = db.execute(
        "SELECT id, action, entity_type, entity_id, details, created_at "
        "FROM activity_logs WHERE user_id=? ORDER BY id DESC LIMIT 25",
        (student_id,),
    ).fetchall()
    return jsonify(
        student=dict(u),
        personal_info=p,
        academic_info=ac,
        custom_fields=custom_list,
        completeness=comp,
        documents=[dict(d) for d in docs],
        applications=[dict(a) for a in apps],
        recent_logs=[dict(l) for l in logs],
    )


# ---- Admin: Admin Accounts List & Creation ----------------------------------------------
@bp.get("/api/admin/admins")
@admin_required
def list_admins():
    rows = get_db().execute(
        """SELECT u.id, u.name, u.email, u.created_at,
                  (SELECT MAX(l.created_at) FROM activity_logs l WHERE l.user_id=u.id AND l.action='login_success') AS last_login,
                  (SELECT COUNT(*) FROM activity_logs l WHERE l.user_id=u.id) AS actions_count
           FROM users u WHERE u.role='admin' ORDER BY u.id ASC"""
    ).fetchall()
    return jsonify([dict(r) for r in rows])


@bp.post("/api/admin/admins")
@admin_required
def create_admin_user():
    d = request.get_json(silent=True) or {}
    name = d.get("name")
    email = d.get("email")
    password = d.get("password") or ""
    if not isinstance(name, str) or not isinstance(email, str):
        return jsonify(error="Valid name and email are required"), 400
    name = name.strip()
    email = email.strip().lower()
    if not name or not EMAIL_RE.match(email):
        return jsonify(error="Valid name and email are required"), 400
    pw_errors = validate_password(password)
    if pw_errors:
        return jsonify(error="Password does not meet policy: " + "; ".join(pw_errors), errors=pw_errors), 400
    db = get_db()
    now = now_ist()
    try:
        cur = db.execute(
            """INSERT INTO users(name,email,password_hash,role,email_verified,email_verified_at,created_at)
               VALUES (?,?,?,'admin',1,?,?)""",
            (name, email, generate_password_hash(password), now, now),
        )
        aid = cur.lastrowid
        log_event(db, "admin_created", "user", aid, f"Created admin account {email}")
        db.commit()
    except sqlite3.IntegrityError:
        return jsonify(error="Email already registered"), 409
    return jsonify(message="Admin created", admin={"id": aid, "name": name, "email": email, "role": "admin"}), 201


# ---- Admin: Activity Logs & Export (date-range filter + pagination + IST) ---------------
def _query_logs_where(q, action, role, date_from, date_to):
    where = " WHERE 1=1"
    params = []
    if action:
        where += " AND action=?"
        params.append(action)
    if role:
        where += " AND actor_role=?"
        params.append(role)
    if date_from:
        where += " AND substr(created_at, 1, 10) >= ?"
        params.append(date_from)
    if date_to:
        where += " AND substr(created_at, 1, 10) <= ?"
        params.append(date_to)
    if q:
        where += " AND (actor_email LIKE ? OR action LIKE ? OR details LIKE ? OR entity_type LIKE ?)"
        params.extend([f"%{q}%"] * 4)
    return where, params


@bp.get("/api/admin/logs")
@admin_required
def get_logs():
    q = (request.args.get("q") or "").strip()
    action = (request.args.get("action") or "").strip()
    role = (request.args.get("role") or "").strip()
    date_from = (request.args.get("from") or "").strip()
    date_to = (request.args.get("to") or "").strip()
    db = get_db()
    where, params = _query_logs_where(q, action, role, date_from, date_to)
    actions = [r["action"] for r in db.execute("SELECT DISTINCT action FROM activity_logs ORDER BY action")]
    total = db.execute("SELECT COUNT(*) FROM activity_logs" + where, params).fetchone()[0]

    if wants_pagination():
        try:
            page = max(1, int(request.args.get("page", 1)))
        except (TypeError, ValueError):
            page = 1
        try:
            per_page = min(max(1, int(request.args.get("per_page", 20))), 200)
        except (TypeError, ValueError):
            per_page = 20
        total_pages = max(1, (total + per_page - 1) // per_page)
        page = min(page, total_pages)
        offset = (page - 1) * per_page
        rows = db.execute(
            "SELECT * FROM activity_logs" + where + " ORDER BY id DESC LIMIT ? OFFSET ?",
            params + [per_page, offset],
        ).fetchall()
        return jsonify(
            total=total, page=page, per_page=per_page, total_pages=total_pages,
            actions=actions, logs=[dict(r) for r in rows],
        )

    try:
        limit = min(max(int(request.args.get("limit", 200)), 1), 1000)
    except (TypeError, ValueError):
        limit = 200
    rows = db.execute(
        "SELECT * FROM activity_logs" + where + " ORDER BY id DESC LIMIT ?",
        params + [limit],
    ).fetchall()
    return jsonify(total=total, actions=actions, logs=[dict(r) for r in rows])


@bp.get("/api/admin/logs/export")
@admin_required
def export_logs():
    q = (request.args.get("q") or "").strip()
    action = (request.args.get("action") or "").strip()
    role = (request.args.get("role") or "").strip()
    date_from = (request.args.get("from") or "").strip()
    date_to = (request.args.get("to") or "").strip()
    db = get_db()
    where, params = _query_logs_where(q, action, role, date_from, date_to)
    rows = db.execute(
        "SELECT * FROM activity_logs" + where + " ORDER BY id DESC LIMIT 5000",
        params,
    ).fetchall()
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["ID", "Timestamp (IST)", "User ID", "Actor Email", "Actor Role", "Action", "Entity Type", "Entity ID", "Details", "IP"])
    for r in rows:
        w.writerow([
            r["id"], r["created_at"], r["user_id"] or "", _csv_safe(r["actor_email"]),
            _csv_safe(r["actor_role"]), _csv_safe(r["action"]), _csv_safe(r["entity_type"]),
            r["entity_id"] or "", _csv_safe(r["details"]), _csv_safe(r["ip_address"]),
        ])
    log_event(db, "logs_exported", "activity_logs", None, f"Exported {len(rows)} log entries", commit=True)
    return Response(
        buf.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": 'attachment; filename="activity_logs.csv"'},
    )
