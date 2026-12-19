"""Shared helpers for dynamic profile fields (Phase 7) and profile locking (Phase 5)."""
import json
from datetime import datetime, timedelta
from common.time_utils import now_ist_dt, now_ist

# Core columns stored in personal_info / academic_info that map directly to eligibility rules
CORE_COLUMN_CRITERIA = {
    "percentage": ("min_percentage",),
    "family_income": ("max_family_income",),
    "dob": ("min_age", "max_age"),
    "category": ("allowed_categories",),
    "gender": ("allowed_genders",),
    "education_level": ("allowed_levels",),
    "state": ("allowed_states",),
    "has_disability": ("requires_disability",),
}

BUILT_IN_PERSONAL_KEYS = {
    "full_name", "dob", "gender", "category", "phone", "pincode", "address", "state",
    "family_income", "has_disability",
}
BUILT_IN_ACADEMIC_KEYS = {
    "education_level", "institution", "course", "current_year", "percentage",
}
BUILT_IN_KEYS = BUILT_IN_PERSONAL_KEYS | BUILT_IN_ACADEMIC_KEYS

UNLOCK_HOURS = 48


def list_profile_fields(db, active_only=True):
    sql = "SELECT * FROM profile_fields"
    if active_only:
        sql += " WHERE is_active=1"
    sql += " ORDER BY section, sort_order, id"
    rows = db.execute(sql).fetchall()
    out = []
    for r in rows:
        opts = None
        if r["options_json"]:
            try:
                opts = json.loads(r["options_json"])
            except ValueError:
                opts = None
        out.append({
            "id": r["id"],
            "key": r["key"],
            "label": r["label"],
            "section": r["section"],
            "type": r["type"],
            "options": opts,
            "is_core": bool(r["is_core"]),
            "is_required": bool(r["is_required"]),
            "is_active": bool(r["is_active"]),
            "sort_order": r["sort_order"],
            "help_text": r["help_text"] or "",
        })
    return out


def load_custom_values(db, uid):
    rows = db.execute(
        "SELECT field_key, value FROM profile_field_values WHERE user_id=?", (uid,)
    ).fetchall()
    return {r["field_key"]: r["value"] for r in rows}


def load_custom_values_batch(db, user_ids):
    if not user_ids:
        return {}
    placeholders = ",".join("?" for _ in user_ids)
    rows = db.execute(
        f"SELECT user_id, field_key, value FROM profile_field_values WHERE user_id IN ({placeholders})",
        list(user_ids),
    ).fetchall()
    out = {}
    for r in rows:
        out.setdefault(r["user_id"], {})[r["field_key"]] = r["value"]
    return out


def criteria_referencing_field(db, key):
    """Return list of scholarship names whose eligibility criteria reference this field key."""
    cols = CORE_COLUMN_CRITERIA.get(key)
    if not cols:
        return []
    conds = []
    for col in cols:
        if col == "requires_disability":
            conds.append("COALESCE(c.requires_disability, 0) != 0")
        else:
            conds.append(f"(c.{col} IS NOT NULL AND c.{col} != '')")
    sql = (
        "SELECT s.name FROM eligibility_criteria c "
        "JOIN scholarships s ON s.id=c.scholarship_id "
        f"WHERE {' OR '.join(conds)} ORDER BY s.name"
    )
    return [r["name"] for r in db.execute(sql).fetchall()]


def compute_completeness_dynamic(db, personal, academic, custom_values=None):
    """Compute profile completeness from the active profile_fields configuration."""
    fields = list_profile_fields(db, active_only=True)
    if not fields:
        # Fallback to static eligibility helper if table somehow empty
        from common.eligibility import profile_completeness
        return profile_completeness(personal, academic)
    custom = custom_values if custom_values is not None else {}
    src = {"personal": personal or {}, "academic": academic or {}}
    required_fields = [f for f in fields if f["is_required"]]
    optional_fields = [f for f in fields if not f["is_required"]]

    def _is_filled(f):
        k, sec = f["key"], f["section"]
        if k in BUILT_IN_KEYS:
            v = src[sec].get(k)
        else:
            v = custom.get(k)
        if f["type"] == "checkbox":
            return v is not None and v != ""
        return v not in (None, "")

    missing = [f["label"] for f in required_fields if not _is_filled(f)]
    opt_missing = [f["label"] for f in optional_fields if not _is_filled(f)]
    total = len(required_fields)
    filled = total - len(missing)
    percent = round(filled / total * 100) if total else 100
    return {
        "filled": filled,
        "total": total,
        "percent": percent,
        "complete": not missing,
        "missing_fields": missing,
        "optional_missing": opt_missing,
    }


def section_lock_state(user_row, section: str):
    """Return dict: locked (bool), unlocked_until (iso or None), can_edit (bool)."""
    lock_col = f"{section}_locked"
    unlock_col = f"{section}_unlocked_until"
    keys = user_row.keys()
    is_locked = bool(user_row[lock_col]) if lock_col in keys else False
    until_s = user_row[unlock_col] if unlock_col in keys else None
    if not is_locked:
        return {"locked": False, "unlocked_until": None, "can_edit": True}
    if until_s:
        try:
            until_dt = datetime.fromisoformat(until_s)
            if until_dt > now_ist_dt():
                return {"locked": True, "unlocked_until": until_s, "can_edit": True}
        except ValueError:
            pass
    return {"locked": True, "unlocked_until": None, "can_edit": False}


def lock_section_after_save(db, uid: int, section: str):
    """Lock a section after save and mark any Approved change request for it as Used."""
    lock_col = f"{section}_locked"
    unlock_col = f"{section}_unlocked_until"
    db.execute(
        f"UPDATE users SET {lock_col}=1, {unlock_col}=NULL WHERE id=?",
        (uid,),
    )
    db.execute(
        """UPDATE profile_change_requests
           SET status='Used'
           WHERE user_id=? AND section=? AND status='Approved'""",
        (uid, section),
    )


def unlock_section_for_hours(db, uid: int, section: str, hours=UNLOCK_HOURS) -> str:
    """Temporarily unlock a locked section for `hours` hours (or until next save)."""
    until_s = (now_ist_dt() + timedelta(hours=hours)).isoformat(timespec="seconds")
    unlock_col = f"{section}_unlocked_until"
    db.execute(f"UPDATE users SET {unlock_col}=? WHERE id=?", (until_s, uid))
    return until_s


def save_custom_values(db, uid: int, section: str, payload: dict):
    """Persist any active custom field values present in `payload` for `section`."""
    fields = [f for f in list_profile_fields(db, active_only=True)
              if f["section"] == section and f["key"] not in BUILT_IN_KEYS]
    errors = []
    to_save = []
    for f in fields:
        k = f["key"]
        if k not in payload:
            continue
        raw = payload[k]
        if f["type"] == "checkbox":
            val = "1" if raw else "0"
        elif raw in (None, ""):
            val = ""
        elif f["type"] == "number":
            try:
                float(raw)
                val = str(raw).strip()
            except (TypeError, ValueError):
                errors.append(f"{f['label']} must be a number")
                continue
        elif f["type"] == "select" and f["options"]:
            sval = str(raw).strip()
            if sval not in f["options"]:
                errors.append(f"{f['label']} must be one of {f['options']}")
                continue
            val = sval
        else:
            val = str(raw).strip()
            if len(val) > 500:
                errors.append(f"{f['label']} is too long (max 500 characters)")
                continue
        to_save.append((k, val))
    if errors:
        return errors[0]
    for k, v in to_save:
        db.execute(
            """INSERT INTO profile_field_values(user_id, field_key, value)
               VALUES (?,?,?)
               ON CONFLICT(user_id, field_key) DO UPDATE SET value=excluded.value""",
            (uid, k, v),
        )
    return None
