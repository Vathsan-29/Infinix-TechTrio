"""Module 8: Eligibility Verification (student-facing check + recommendations).
All logic lives in common/eligibility.py, shared with Modules 9 and 13."""
from flask import Blueprint, jsonify
from common.auth_utils import login_required, current_user, current_user_id
from common.db import get_db
from common.eligibility import check_scholarship, load_profile, recommend

bp = Blueprint("eligibility", __name__, url_prefix="/api/eligibility")


@bp.get("/check/<int:sid>")
@login_required
def check_one(sid):
    """BUG-8: Allow read-only check on inactive scholarship if student has an application (or admin)."""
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
    p, a = load_profile(db, user["id"])
    ev = check_scholarship(s, c, p, a)
    return jsonify(scholarship_id=sid, name=s["name"], eligible=ev["eligible"],
                   status=ev["status"], open=ev["open"], can_apply=ev["can_apply"],
                   score=ev["score"], reasons=ev["reasons"], fixes=ev["fixes"])


@bp.get("/recommendations")
@login_required
def recommendations():
    return jsonify(recommend(get_db(), current_user_id())["recommendations"])
