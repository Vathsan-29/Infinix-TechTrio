"""Module 5: Scholarship Listing (browse / search / filter / sort for students)."""
from datetime import timedelta
from flask import Blueprint, request, jsonify
from common.auth_utils import login_required, current_user
from common.db import get_db
from common.pagination import wants_pagination, paginate_list
from common.time_utils import today_ist, days_until

bp = Blueprint("listing", __name__, url_prefix="/api/scholarships")


@bp.get("")
@login_required
def list_scholarships():
    q = (request.args.get("q") or "").strip()
    min_amount = request.args.get("min_amount")
    closing_soon = request.args.get("closing_soon") in ("1", "true", "yes")
    sort = request.args.get("sort") or "deadline"
    today = today_ist()
    sql = "SELECT * FROM scholarships WHERE is_active=1 AND (deadline IS NULL OR deadline>=?)"
    params = [today.isoformat()]
    if q:
        sql += " AND (name LIKE ? OR provider LIKE ? OR description LIKE ?)"
        params += [f"%{q}%"] * 3
    if min_amount not in (None, ""):
        try:
            sql += " AND amount>=?"
            params.append(float(min_amount))
        except ValueError:
            pass
    if closing_soon:
        sql += " AND deadline IS NOT NULL AND deadline<=?"
        params.append((today + timedelta(days=14)).isoformat())
    order_map = {
        "deadline": "deadline IS NULL, deadline",
        "amount_desc": "amount IS NULL, amount DESC, deadline IS NULL, deadline",
        "amount_asc": "amount IS NULL, amount ASC, deadline IS NULL, deadline",
        "name": "name COLLATE NOCASE ASC",
    }
    sql += " ORDER BY " + order_map.get(sort, order_map["deadline"])
    rows = get_db().execute(sql, params).fetchall()
    items = [{**dict(r), "days_left": days_until(r["deadline"])} for r in rows]
    return jsonify(paginate_list(items) if wants_pagination() else items)


@bp.get("/<int:sid>")
@login_required
def scholarship_detail(sid):
    """BUG-8: Allow read-only access to inactive/expired scholarships if student applied (or admin)."""
    db = get_db()
    user = current_user()
    s = db.execute("SELECT * FROM scholarships WHERE id=?", (sid,)).fetchone()
    if not s:
        return jsonify(error="Scholarship not found"), 404
    if not s["is_active"] and user["role"] != "admin":
        has_app = db.execute(
            "SELECT 1 FROM applications WHERE user_id=? AND scholarship_id=? LIMIT 1",
            (user["id"], sid),
        ).fetchone()
        if not has_app:
            return jsonify(error="Scholarship not found"), 404
    c = db.execute("SELECT * FROM eligibility_criteria WHERE scholarship_id=?", (sid,)).fetchone()
    docs = [r["doc_type"] for r in db.execute(
        "SELECT doc_type FROM scholarship_documents WHERE scholarship_id=? ORDER BY doc_type", (sid,))]
    sdict = dict(s)
    sdict["days_left"] = days_until(s["deadline"])
    return jsonify(scholarship=sdict, criteria=dict(c) if c else None, required_documents=docs)
