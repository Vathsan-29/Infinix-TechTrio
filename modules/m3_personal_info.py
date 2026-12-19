"""Module 3: Personal Information, Profile Lock, Change Requests & Dynamic Profile Fields."""
import json
import re
from datetime import date
from flask import Blueprint, request, jsonify
from common.auth_utils import login_required, admin_required, current_user, current_user_id
from common.constants import CATEGORIES, GENDERS, INDIAN_STATES
from common.db import get_db
from common.logger import log_event, notify_user
from common.profile_config import (
    BUILT_IN_KEYS,
    criteria_referencing_field,
    list_profile_fields,
    load_custom_values,
    lock_section_after_save,
    save_custom_values,
    section_lock_state,
    unlock_section_for_hours,
)
from common.time_utils import now_ist, today_ist

bp = Blueprint("personal", __name__)
PHONE_RE = re.compile(r"^[6-9]\d{9}$")
PINCODE_RE = re.compile(r"^\d{6}$")
FIELD_KEY_RE = re.compile(r"^[a-z][a-z0-9_]{1,40}$")
FIELD_TYPES = ("text", "number", "date", "select", "checkbox")


def _normalize_phone(raw):
    s = re.sub(r"[\s\-()]", "", str(raw))
    if s.startswith("+91") and len(s) == 13:
        s = s[3:]
    elif s.startswith("91") and len(s) == 12:
        s = s[2:]
    return s


def validate_personal_partial(d):
    """Validate only the keys present in `d`. Returns (error, cleaned_dict)."""
    cleaned = {}
    if "full_name" in d:
        v = d["full_name"]
        if v not in (None, ""):
            if not isinstance(v, str) or len(v.strip()) > 120:
                return "full_name must be text up to 120 characters", None
            cleaned["full_name"] = v.strip() or None
        else:
            cleaned["full_name"] = None

    if "dob" in d:
        v = d["dob"]
        if v not in (None, ""):
            try:
                parsed = date.fromisoformat(str(v))
                if parsed > today_ist():
                    return "dob cannot be in the future", None
                cleaned["dob"] = parsed.isoformat()
            except (ValueError, TypeError):
                return "dob must be YYYY-MM-DD", None
        else:
            cleaned["dob"] = None

    if "gender" in d:
        v = d["gender"]
        if v not in (None, ""):
            if v not in GENDERS:
                return f"gender must be one of {sorted(GENDERS)}", None
            cleaned["gender"] = v
        else:
            cleaned["gender"] = None

    if "category" in d:
        v = d["category"]
        if v not in (None, ""):
            if v not in CATEGORIES:
                return f"category must be one of {sorted(CATEGORIES)}", None
            cleaned["category"] = v
        else:
            cleaned["category"] = None

    if "phone" in d:
        v = d["phone"]
        if v not in (None, ""):
            if not isinstance(v, str):
                return "phone must be a 10-digit Indian mobile number", None
            norm = _normalize_phone(v)
            if not PHONE_RE.match(norm):
                return "phone must be a valid 10-digit Indian mobile number (starting with 6-9)", None
            cleaned["phone"] = norm
        else:
            cleaned["phone"] = None

    if "pincode" in d:
        v = d["pincode"]
        if v not in (None, ""):
            s = str(v).strip()
            if not PINCODE_RE.match(s):
                return "pincode must be a 6-digit number", None
            cleaned["pincode"] = s
        else:
            cleaned["pincode"] = None

    if "address" in d:
        v = d["address"]
        if v not in (None, ""):
            if not isinstance(v, str) or len(v) > 500:
                return "address must be text up to 500 characters", None
            cleaned["address"] = v.strip() or None
        else:
            cleaned["address"] = None

    if "state" in d:
        v = d["state"]
        if v not in (None, ""):
            if not isinstance(v, str):
                return "state must be a valid Indian state or union territory", None
            sv = v.strip()
            canon = {s.lower(): s for s in INDIAN_STATES}
            if sv.lower() not in canon:
                return "state must be a valid Indian state or union territory", None
            cleaned["state"] = canon[sv.lower()]
        else:
            cleaned["state"] = None

    if "family_income" in d:
        v = d["family_income"]
        if v not in (None, ""):
            try:
                income = float(v)
            except (TypeError, ValueError):
                return "family_income must be a number", None
            if income < 0:
                return "family_income cannot be negative", None
            cleaned["family_income"] = income
        else:
            cleaned["family_income"] = None

    if "has_disability" in d:
        cleaned["has_disability"] = 1 if d["has_disability"] else 0

    return None, cleaned


@bp.get("/api/profile/personal")
@login_required
def get_personal():
    db = get_db()
    uid = current_user_id()
    row = db.execute("SELECT * FROM personal_info WHERE user_id=?", (uid,)).fetchone()
    data = dict(row) if row else {}
    custom = load_custom_values(db, uid)
    # Include custom personal fields inline under custom_fields
    personal_custom_keys = {
        f["key"] for f in list_profile_fields(db, active_only=False)
        if f["section"] == "personal" and f["key"] not in BUILT_IN_KEYS
    }
    data["custom_fields"] = {k: v for k, v in custom.items() if k in personal_custom_keys}
    data["_lock"] = section_lock_state(current_user(), "personal")
    return jsonify(data)


@bp.put("/api/profile/personal")
@login_required
def save_personal():
    user = current_user()
    lock = section_lock_state(user, "personal")
    if not lock["can_edit"]:
        return jsonify(
            error="Personal profile is locked after saving. Submit an edit request from Settings.",
            code="profile_locked",
        ), 403

    d = request.get_json(silent=True)
    if not isinstance(d, dict):
        return jsonify(error="JSON object body required"), 400
    err, cleaned = validate_personal_partial(d)
    if err:
        return jsonify(error=err), 400

    db = get_db()
    uid = user["id"]
    custom_payload = d.get("custom_fields") if isinstance(d.get("custom_fields"), dict) else {}
    # Also accept custom field keys passed at top level
    merged_custom = {**d, **custom_payload}
    cerr = save_custom_values(db, uid, "personal", merged_custom)
    if cerr:
        db.rollback()
        return jsonify(error=cerr), 400

    if cleaned:
        existing = db.execute("SELECT 1 FROM personal_info WHERE user_id=?", (uid,)).fetchone()
        if existing:
            sets = ", ".join(f"{k}=?" for k in cleaned)
            db.execute(
                f"UPDATE personal_info SET {sets} WHERE user_id=?",
                list(cleaned.values()) + [uid],
            )
        else:
            cols = ["user_id"] + list(cleaned.keys())
            placeholders = ", ".join("?" for _ in cols)
            db.execute(
                f"INSERT INTO personal_info({', '.join(cols)}) VALUES ({placeholders})",
                [uid] + list(cleaned.values()),
            )
    else:
        db.execute("INSERT OR IGNORE INTO personal_info(user_id) VALUES (?)", (uid,))

    lock_section_after_save(db, uid, "personal")
    changed = sorted(list(cleaned.keys()) + [k for k in custom_payload.keys()])
    log_event(
        db, "personal_profile_updated", "personal_info", uid,
        f"Updated personal profile fields: {', '.join(changed) or 'none'} (section locked)",
    )
    db.commit()
    return jsonify(message="Personal information saved and locked", locked=True)


# ---- Profile Fields Configuration (Phase 7) ----------------------------------------------
@bp.get("/api/profile/fields")
@login_required
def get_active_profile_fields():
    return jsonify(list_profile_fields(get_db(), active_only=True))


@bp.get("/api/admin/profile-fields")
@admin_required
def admin_list_profile_fields():
    db = get_db()
    fields = list_profile_fields(db, active_only=False)
    for f in fields:
        f["used_by_criteria"] = criteria_referencing_field(db, f["key"])
        f["stored_value_count"] = db.execute(
            "SELECT COUNT(*) FROM profile_field_values WHERE field_key=?", (f["key"],)
        ).fetchone()[0]
    return jsonify(fields)


@bp.post("/api/admin/profile-fields")
@admin_required
def admin_create_profile_field():
    d = request.get_json(silent=True) or {}
    key = d.get("key")
    lbl = d.get("label")
    section = d.get("section")
    ftype = d.get("type")
    options = d.get("options")
    help_text = d.get("help_text") or ""
    if not isinstance(key, str) or not FIELD_KEY_RE.match(key.strip().lower()):
        return jsonify(error="key must be lowercase letters/digits/underscores (2-41 chars, starting with a letter)"), 400
    key = key.strip().lower()
    if key in BUILT_IN_KEYS:
        return jsonify(error="key collides with a built-in field"), 409
    if not isinstance(lbl, str) or not lbl.strip():
        return jsonify(error="label is required"), 400
    if section not in ("personal", "academic"):
        return jsonify(error="section must be 'personal' or 'academic'"), 400
    if ftype not in FIELD_TYPES:
        return jsonify(error=f"type must be one of {list(FIELD_TYPES)}"), 400
    opts_json = None
    if ftype == "select":
        if isinstance(options, str):
            options = [x.strip() for x in options.split(",") if x.strip()]
        if not isinstance(options, list) or not options:
            return jsonify(error="select fields require at least one option"), 400
        opts_json = json.dumps([str(x).strip() for x in options if str(x).strip()])
    try:
        sort_order = int(d.get("sort_order", 100))
    except (TypeError, ValueError):
        sort_order = 100

    db = get_db()
    if db.execute("SELECT 1 FROM profile_fields WHERE key=?", (key,)).fetchone():
        return jsonify(error="A profile field with this key already exists"), 409
    cur = db.execute(
        """INSERT INTO profile_fields
           (key, label, section, type, options_json, is_core, is_required, is_active, sort_order, help_text)
           VALUES (?,?,?,?,?,0,?,1,?,?)""",
        (key, lbl.strip(), section, ftype, opts_json, 1 if d.get("is_required") else 0, sort_order, str(help_text).strip()[:200]),
    )
    fid = cur.lastrowid
    log_event(db, "profile_field_created", "profile_field", fid, f"Created profile field '{key}' ({section}, {ftype})", commit=True)
    return jsonify(message="Profile field created", id=fid, key=key), 201


@bp.put("/api/admin/profile-fields/<int:fid>")
@admin_required
def admin_update_profile_field(fid):
    d = request.get_json(silent=True) or {}
    db = get_db()
    row = db.execute("SELECT * FROM profile_fields WHERE id=?", (fid,)).fetchone()
    if not row:
        return jsonify(error="Profile field not found"), 404

    new_req = bool(d["is_required"]) if "is_required" in d else bool(row["is_required"])
    new_active = bool(d["is_active"]) if "is_active" in d else bool(row["is_active"])

    # Guard: criteria-referenced fields cannot be made optional or inactive
    refs = criteria_referencing_field(db, row["key"])
    if refs and (not new_req or not new_active):
        return jsonify(
            error=f"Cannot make '{row['label']}' optional or inactive because it is used by scholarship criteria: {', '.join(refs[:5])}",
            code="field_in_use_by_criteria",
            scholarships=refs,
        ), 400

    sets, vals = ["is_required=?", "is_active=?"], [1 if new_req else 0, 1 if new_active else 0]
    if "label" in d and isinstance(d["label"], str) and d["label"].strip():
        sets.append("label=?")
        vals.append(d["label"].strip())
    if "help_text" in d and isinstance(d["help_text"], str):
        sets.append("help_text=?")
        vals.append(d["help_text"].strip()[:200])
    if "sort_order" in d:
        try:
            sets.append("sort_order=?")
            vals.append(int(d["sort_order"]))
        except (TypeError, ValueError):
            return jsonify(error="sort_order must be an integer"), 400
    if "options" in d and row["type"] == "select" and not row["is_core"]:
        opts = d["options"]
        if isinstance(opts, str):
            opts = [x.strip() for x in opts.split(",") if x.strip()]
        if not isinstance(opts, list) or not opts:
            return jsonify(error="select fields require at least one option"), 400
        sets.append("options_json=?")
        vals.append(json.dumps([str(x).strip() for x in opts if str(x).strip()]))

    db.execute(f"UPDATE profile_fields SET {', '.join(sets)} WHERE id=?", vals + [fid])
    log_event(
        db, "profile_field_updated", "profile_field", fid,
        f"Updated profile field '{row['key']}' (required={new_req}, active={new_active})",
        commit=True,
    )
    return jsonify(message="Profile field updated")


@bp.delete("/api/admin/profile-fields/<int:fid>")
@admin_required
def admin_delete_profile_field(fid):
    db = get_db()
    row = db.execute("SELECT * FROM profile_fields WHERE id=?", (fid,)).fetchone()
    if not row:
        return jsonify(error="Profile field not found"), 404
    if row["is_core"] or row["key"] in BUILT_IN_KEYS:
        return jsonify(error="Built-in core fields cannot be deleted; deactivate instead if allowed"), 400
    has_values = db.execute(
        "SELECT 1 FROM profile_field_values WHERE field_key=? LIMIT 1", (row["key"],)
    ).fetchone()
    if has_values:
        # Never hard-delete a field that has stored values — deactivate it
        db.execute("UPDATE profile_fields SET is_active=0 WHERE id=?", (fid,))
        log_event(db, "profile_field_deactivated", "profile_field", fid,
                  f"Deactivated profile field '{row['key']}' (has stored student values)", commit=True)
        return jsonify(message="Field has student values, so it was deactivated instead of deleted", deactivated=True)
    db.execute("DELETE FROM profile_fields WHERE id=?", (fid,))
    log_event(db, "profile_field_deleted", "profile_field", fid, f"Deleted custom field '{row['key']}'", commit=True)
    return jsonify(message="Profile field deleted", deleted=True)


# ---- Profile Change Requests (Phase 5) ---------------------------------------------------
@bp.get("/api/profile/lock-status")
@login_required
def get_lock_status():
    u = current_user()
    db = get_db()
    pending = db.execute(
        "SELECT * FROM profile_change_requests WHERE user_id=? AND status='Pending' ORDER BY id DESC LIMIT 1",
        (u["id"],),
    ).fetchone()
    return jsonify(
        personal=section_lock_state(u, "personal"),
        academic=section_lock_state(u, "academic"),
        pending_request=dict(pending) if pending else None,
    )


@bp.get("/api/profile/change-requests")
@login_required
def my_change_requests():
    rows = get_db().execute(
        "SELECT * FROM profile_change_requests WHERE user_id=? ORDER BY id DESC",
        (current_user_id(),),
    ).fetchall()
    return jsonify([dict(r) for r in rows])


@bp.post("/api/profile/change-requests")
@login_required
def create_change_request():
    u = current_user()
    if u["role"] == "admin":
        return jsonify(error="Admins do not use student profile change requests"), 403
    d = request.get_json(silent=True) or {}
    section = (d.get("section") or "").strip().lower()
    reason = (d.get("reason") or "").strip()
    if section not in ("personal", "academic"):
        return jsonify(error="section must be 'personal' or 'academic'"), 400
    if not reason or len(reason) < 5:
        return jsonify(error="Please provide a clear reason (at least 5 characters)"), 400
    if len(reason) > 500:
        return jsonify(error="Reason must be under 500 characters"), 400

    db = get_db()
    if db.execute(
        "SELECT 1 FROM profile_change_requests WHERE user_id=? AND status='Pending' LIMIT 1",
        (u["id"],),
    ).fetchone():
        return jsonify(error="You already have a pending profile change request"), 409

    lock = section_lock_state(u, section)
    if not lock["locked"]:
        return jsonify(error=f"Your {section} profile is not locked yet — you can edit it directly."), 400

    now = now_ist()
    rid = db.execute(
        """INSERT INTO profile_change_requests(user_id, section, reason, status, requested_at)
           VALUES (?,?,?,'Pending',?)""",
        (u["id"], section, reason, now),
    ).lastrowid
    log_event(
        db, "profile_change_requested", "profile_change_request", rid,
        f"Requested unlock for {section} profile: {reason}", commit=True,
    )
    return jsonify(message="Edit request submitted for admin approval", id=rid, status="Pending"), 201


@bp.delete("/api/profile/change-requests/<int:rid>")
@login_required
def cancel_change_request(rid):
    uid = current_user_id()
    db = get_db()
    cur = db.execute(
        "UPDATE profile_change_requests SET status='Cancelled', decided_at=? "
        "WHERE id=? AND user_id=? AND status='Pending'",
        (now_ist(), rid, uid),
    )
    if cur.rowcount == 0:
        return jsonify(error="Pending request not found"), 404
    log_event(db, "profile_change_cancelled", "profile_change_request", rid, "Student cancelled change request", commit=True)
    return jsonify(message="Request cancelled")


@bp.get("/api/admin/profile-requests")
@admin_required
def admin_list_profile_requests():
    status = (request.args.get("status") or "Pending").strip()
    sql = (
        "SELECT r.*, u.name AS student_name, u.email AS student_email, ad.name AS admin_name "
        "FROM profile_change_requests r "
        "JOIN users u ON u.id=r.user_id "
        "LEFT JOIN users ad ON ad.id=r.admin_id WHERE 1=1"
    )
    params = []
    if status != "All":
        sql += " AND r.status=?"
        params.append(status)
    sql += " ORDER BY CASE r.status WHEN 'Pending' THEN 0 ELSE 1 END, r.id DESC"
    rows = get_db().execute(sql, params).fetchall()
    return jsonify([dict(r) for r in rows])


@bp.post("/api/admin/profile-requests/<int:rid>/decide")
@admin_required
def admin_decide_profile_request(rid):
    d = request.get_json(silent=True) or {}
    decision = (d.get("decision") or "").strip().lower()
    note = (d.get("note") or d.get("admin_note") or "").strip()
    if decision not in ("approve", "reject"):
        return jsonify(error="decision must be 'approve' or 'reject'"), 400
    if decision == "reject" and not note:
        return jsonify(error="A note explaining the rejection is required"), 400

    db = get_db()
    req = db.execute(
        "SELECT r.*, u.email AS student_email FROM profile_change_requests r "
        "JOIN users u ON u.id=r.user_id WHERE r.id=?",
        (rid,),
    ).fetchone()
    if not req:
        return jsonify(error="Request not found"), 404
    if req["status"] != "Pending":
        return jsonify(error=f"Request is already {req['status']}"), 409

    now = now_ist()
    expires_at = None
    if decision == "approve":
        new_status = "Approved"
        expires_at = unlock_section_for_hours(db, req["user_id"], req["section"], hours=48)
        ntitle = f"Profile edit approved ({req['section'].title()})"
        nmsg = f"Your request to edit your {req['section']} profile was approved. You have 48 hours to make one save." + (f" Note: {note}" if note else "")
    else:
        new_status = "Rejected"
        ntitle = f"Profile edit rejected ({req['section'].title()})"
        nmsg = f"Your request to edit your {req['section']} profile was rejected. Reason: {note}"

    db.execute(
        """UPDATE profile_change_requests
           SET status=?, admin_id=?, admin_note=?, decided_at=?, expires_at=?
           WHERE id=?""",
        (new_status, current_user_id(), note or None, now, expires_at, rid),
    )
    log_event(
        db, f"profile_change_{new_status.lower()}", "profile_change_request", rid,
        f"{new_status} {req['section']} edit request for student #{req['user_id']}" + (f" ({note})" if note else ""),
    )
    notify_user(db, req["user_id"], f"profile_change_{new_status.lower()}", ntitle, nmsg, "#/settings")
    db.commit()
    return jsonify(message=f"Request {new_status.lower()}", status=new_status, expires_at=expires_at)
