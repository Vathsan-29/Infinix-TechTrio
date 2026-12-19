"""Module 4: Academic Information (partial update + profile lock + custom fields)."""
from flask import Blueprint, request, jsonify
from common.auth_utils import login_required, current_user, current_user_id
from common.constants import EDUCATION_LEVELS
from common.db import get_db
from common.logger import log_event
from common.profile_config import (
    BUILT_IN_KEYS,
    list_profile_fields,
    load_custom_values,
    lock_section_after_save,
    save_custom_values,
    section_lock_state,
)

bp = Blueprint("academic", __name__, url_prefix="/api/profile/academic")


@bp.get("")
@login_required
def get_academic():
    db = get_db()
    uid = current_user_id()
    row = db.execute("SELECT * FROM academic_info WHERE user_id=?", (uid,)).fetchone()
    data = dict(row) if row else {}
    custom = load_custom_values(db, uid)
    academic_custom_keys = {
        f["key"] for f in list_profile_fields(db, active_only=False)
        if f["section"] == "academic" and f["key"] not in BUILT_IN_KEYS
    }
    data["custom_fields"] = {k: v for k, v in custom.items() if k in academic_custom_keys}
    data["_lock"] = section_lock_state(current_user(), "academic")
    return jsonify(data)


@bp.put("")
@login_required
def save_academic():
    user = current_user()
    lock = section_lock_state(user, "academic")
    if not lock["can_edit"]:
        return jsonify(
            error="Academic profile is locked after saving. Submit an edit request from Settings.",
            code="profile_locked",
        ), 403

    d = request.get_json(silent=True)
    if not isinstance(d, dict):
        return jsonify(error="JSON object body required"), 400

    db = get_db()
    uid = user["id"]
    existing = db.execute("SELECT * FROM academic_info WHERE user_id=?", (uid,)).fetchone()
    cleaned = {}

    if "education_level" in d or not existing:
        lvl = d.get("education_level")
        if lvl not in EDUCATION_LEVELS:
            return jsonify(error=f"education_level must be one of {sorted(EDUCATION_LEVELS)}"), 400
        cleaned["education_level"] = lvl

    if "percentage" in d or not existing:
        try:
            pct = float(d.get("percentage"))
        except (TypeError, ValueError):
            return jsonify(error="percentage must be a number"), 400
        if not 0 <= pct <= 100:
            return jsonify(error="percentage must be between 0 and 100"), 400
        cleaned["percentage"] = pct

    if "current_year" in d:
        year = d["current_year"]
        if year not in (None, ""):
            try:
                year = int(year)
            except (TypeError, ValueError):
                return jsonify(error="current_year must be a whole number"), 400
            if year < 1 or year > 15:
                return jsonify(error="current_year must be between 1 and 15"), 400
            cleaned["current_year"] = year
        else:
            cleaned["current_year"] = None

    for key in ("institution", "course"):
        if key in d:
            v = d[key]
            if v not in (None, ""):
                if not isinstance(v, str) or len(v) > 200:
                    return jsonify(error=f"{key} must be text up to 200 characters"), 400
                cleaned[key] = v.strip() or None
            else:
                cleaned[key] = None

    custom_payload = d.get("custom_fields") if isinstance(d.get("custom_fields"), dict) else {}
    cerr = save_custom_values(db, uid, "academic", {**d, **custom_payload})
    if cerr:
        db.rollback()
        return jsonify(error=cerr), 400

    if existing:
        if cleaned:
            sets = ", ".join(f"{k}=?" for k in cleaned)
            db.execute(
                f"UPDATE academic_info SET {sets} WHERE user_id=?",
                list(cleaned.values()) + [uid],
            )
    else:
        cols = ["user_id"] + list(cleaned.keys())
        placeholders = ", ".join("?" for _ in cols)
        db.execute(
            f"INSERT INTO academic_info({', '.join(cols)}) VALUES ({placeholders})",
            [uid] + list(cleaned.values()),
        )

    lock_section_after_save(db, uid, "academic")
    log_event(
        db, "academic_profile_updated", "academic_info", uid,
        f"Updated academic profile fields: {', '.join(sorted(cleaned.keys()))} (section locked)",
    )
    db.commit()
    return jsonify(message="Academic information saved and locked", locked=True)
