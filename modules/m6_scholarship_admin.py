"""Module 6: Scholarship Administration (admin CRUD + pagination + strict type checks)."""
from datetime import date
from flask import Blueprint, request, jsonify
from common.auth_utils import admin_required
from common.db import get_db
from common.logger import log_event
from common.pagination import wants_pagination, paginate_list
from common.time_utils import now_ist

bp = Blueprint("sch_admin", __name__, url_prefix="/api/admin/scholarships")
FIELDS = ("name", "provider", "description", "amount", "deadline", "is_active")


def _validate(d, partial=False):
    if not isinstance(d, dict):
        return "JSON object body required"
    if not partial or "name" in d:
        nm = d.get("name")
        if not isinstance(nm, str) or not nm.strip():
            return "name must be a non-empty string"
        if len(nm.strip()) > 200:
            return "name must be at most 200 characters"
    for txt_field in ("provider", "description"):
        if txt_field in d and d[txt_field] is not None and not isinstance(d[txt_field], str):
            return f"{txt_field} must be a string"
    if "deadline" in d and d["deadline"] not in (None, ""):
        if not isinstance(d["deadline"], str):
            return "deadline must be YYYY-MM-DD"
        try:
            date.fromisoformat(d["deadline"])
        except (ValueError, TypeError):
            return "deadline must be YYYY-MM-DD"
    if "amount" in d and d["amount"] not in (None, ""):
        if isinstance(d["amount"], bool):
            return "amount must be a number"
        try:
            if float(d["amount"]) < 0:
                return "amount cannot be negative"
        except (TypeError, ValueError):
            return "amount must be a number"
    return None


def _clean(d):
    """Normalise incoming validated values to what the table stores."""
    out = {}
    for k in FIELDS:
        if k not in d:
            continue
        v = d[k]
        if k == "name":
            v = v.strip()
        elif k in ("provider", "description"):
            v = v.strip() if isinstance(v, str) else None
        elif k == "amount":
            v = float(v) if v not in (None, "") else None
        elif k == "deadline":
            v = v or None
        elif k == "is_active":
            v = 1 if v else 0
        out[k] = v
    return out


@bp.get("")
@admin_required
def all_scholarships():
    q = (request.args.get("q") or "").strip()
    active = (request.args.get("active") or "all").strip().lower()
    sql = (
        "SELECT s.*, (SELECT COUNT(*) FROM applications a WHERE a.scholarship_id=s.id) AS application_count "
        "FROM scholarships s WHERE 1=1"
    )
    params = []
    if q:
        sql += " AND (s.name LIKE ? OR s.provider LIKE ?)"
        params.extend([f"%{q}%", f"%{q}%"])
    if active == "active":
        sql += " AND s.is_active=1"
    elif active == "inactive":
        sql += " AND s.is_active=0"
    sql += " ORDER BY s.id DESC"
    rows = [dict(r) for r in get_db().execute(sql, params).fetchall()]
    return jsonify(paginate_list(rows) if wants_pagination() else rows)


@bp.post("")
@admin_required
def create():
    d = request.get_json(silent=True) or {}
    err = _validate(d)
    if err:
        return jsonify(error=err), 400
    c = _clean(d)
    db = get_db()
    cur = db.execute(
        "INSERT INTO scholarships(name,provider,description,amount,deadline,is_active,created_at) VALUES (?,?,?,?,?,?,?)",
        (c["name"], c.get("provider"), c.get("description"), c.get("amount"),
         c.get("deadline"), c.get("is_active", 1), now_ist()),
    )
    sid = cur.lastrowid
    log_event(db, "scholarship_created", "scholarship", sid, f"Created scholarship '{c['name']}'")
    db.commit()
    return jsonify(message="Scholarship created", id=sid), 201


@bp.put("/<int:sid>")
@admin_required
def update(sid):
    d = request.get_json(silent=True) or {}
    err = _validate(d, partial=True)
    if err:
        return jsonify(error=err), 400
    c = _clean(d)
    if not c:
        return jsonify(error="No updatable fields provided"), 400
    db = get_db()
    cur = db.execute(f"UPDATE scholarships SET {', '.join(k + '=?' for k in c)} WHERE id=?",
                     list(c.values()) + [sid])
    if cur.rowcount == 0:
        db.rollback()
        return jsonify(error="Scholarship not found"), 404
    log_event(db, "scholarship_updated", "scholarship", sid, f"Updated fields: {', '.join(sorted(c))}")
    db.commit()
    return jsonify(message="Scholarship updated")


@bp.delete("/<int:sid>")
@admin_required
def delete(sid):
    db = get_db()
    if db.execute("SELECT 1 FROM applications WHERE scholarship_id=? LIMIT 1", (sid,)).fetchone():
        return jsonify(error="Scholarship has applications and cannot be deleted; "
                             "set is_active to false instead"), 409
    row = db.execute("SELECT name FROM scholarships WHERE id=?", (sid,)).fetchone()
    if row is None:
        return jsonify(error="Scholarship not found"), 404
    db.execute("DELETE FROM scholarships WHERE id=?", (sid,))
    log_event(db, "scholarship_deleted", "scholarship", sid, f"Deleted scholarship '{row['name']}'")
    db.commit()
    return jsonify(message="Scholarship deleted")
