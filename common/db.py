"""Single persistence layer for the whole platform: sqlite3 (no ORM).

Includes ordered, idempotent schema migrations tracked via `schema_version`.
"""
import json
import sqlite3
from flask import g, current_app
from common.time_utils import to_ist_iso, now_ist

SCHEMA = """
CREATE TABLE IF NOT EXISTS schema_version (
    version INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    applied_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'student' CHECK (role IN ('student','admin')),
    email_verified INTEGER NOT NULL DEFAULT 0,
    email_verified_at TEXT,
    personal_locked INTEGER NOT NULL DEFAULT 0,
    academic_locked INTEGER NOT NULL DEFAULT 0,
    personal_unlocked_until TEXT,
    academic_unlocked_until TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS personal_info (
    user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    full_name TEXT, dob TEXT, gender TEXT, category TEXT,
    phone TEXT, pincode TEXT, address TEXT, state TEXT,
    family_income REAL, has_disability INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS academic_info (
    user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    education_level TEXT, institution TEXT, course TEXT,
    current_year INTEGER, percentage REAL
);

CREATE TABLE IF NOT EXISTS scholarships (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL, provider TEXT, description TEXT,
    amount REAL, deadline TEXT, is_active INTEGER DEFAULT 1,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS eligibility_criteria (
    scholarship_id INTEGER PRIMARY KEY REFERENCES scholarships(id) ON DELETE CASCADE,
    min_percentage REAL, max_family_income REAL,
    min_age INTEGER, max_age INTEGER,
    allowed_categories TEXT, allowed_genders TEXT,
    allowed_levels TEXT, allowed_states TEXT,
    requires_disability INTEGER DEFAULT 0
);

-- Which document types a scholarship requires
CREATE TABLE IF NOT EXISTS scholarship_documents (
    scholarship_id INTEGER NOT NULL REFERENCES scholarships(id) ON DELETE CASCADE,
    doc_type TEXT NOT NULL,
    PRIMARY KEY (scholarship_id, doc_type)
);

-- A student's document vault: one current file per document type
CREATE TABLE IF NOT EXISTS documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    doc_type TEXT NOT NULL,
    original_name TEXT NOT NULL,
    stored_name TEXT NOT NULL,
    mime_type TEXT NOT NULL,
    size_bytes INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'Pending' CHECK (status IN ('Pending','Verified','Rejected')),
    remarks TEXT,
    uploaded_at TEXT NOT NULL,
    reviewed_by INTEGER REFERENCES users(id),
    reviewed_at TEXT,
    UNIQUE (user_id, doc_type)
);

CREATE TABLE IF NOT EXISTS applications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    scholarship_id INTEGER NOT NULL REFERENCES scholarships(id),
    status TEXT NOT NULL DEFAULT 'Submitted'
        CHECK (status IN ('Submitted','Under Review','Approved','Rejected','Withdrawn')),
    match_score REAL DEFAULT 0,
    remarks TEXT,
    reapply_count INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    submitted_at TEXT,
    updated_at TEXT NOT NULL,
    UNIQUE (user_id, scholarship_id)
);

CREATE TABLE IF NOT EXISTS status_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    application_id INTEGER NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
    status TEXT NOT NULL,
    note TEXT,
    changed_by INTEGER REFERENCES users(id),
    changed_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS activity_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    actor_email TEXT,
    actor_role TEXT,
    action TEXT NOT NULL,
    entity_type TEXT,
    entity_id INTEGER,
    details TEXT,
    ip_address TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    type TEXT NOT NULL,
    title TEXT NOT NULL,
    message TEXT NOT NULL,
    link TEXT,
    is_read INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS password_resets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    code_hash TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    used INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS bookmarks (
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    scholarship_id INTEGER NOT NULL REFERENCES scholarships(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL,
    PRIMARY KEY (user_id, scholarship_id)
);

CREATE TABLE IF NOT EXISTS profile_change_requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    section TEXT NOT NULL CHECK (section IN ('personal','academic')),
    reason TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'Pending'
        CHECK (status IN ('Pending','Approved','Rejected','Used','Cancelled')),
    admin_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    admin_note TEXT,
    requested_at TEXT NOT NULL,
    decided_at TEXT,
    expires_at TEXT
);

CREATE TABLE IF NOT EXISTS profile_fields (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    key TEXT NOT NULL UNIQUE,
    label TEXT NOT NULL,
    section TEXT NOT NULL CHECK (section IN ('personal','academic')),
    type TEXT NOT NULL CHECK (type IN ('text','number','date','select','checkbox')),
    options_json TEXT,
    is_core INTEGER NOT NULL DEFAULT 0,
    is_required INTEGER NOT NULL DEFAULT 0,
    is_active INTEGER NOT NULL DEFAULT 1,
    sort_order INTEGER NOT NULL DEFAULT 100,
    help_text TEXT
);

CREATE TABLE IF NOT EXISTS profile_field_values (
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    field_key TEXT NOT NULL REFERENCES profile_fields(key),
    value TEXT,
    PRIMARY KEY (user_id, field_key)
);

CREATE TABLE IF NOT EXISTS email_otps (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    purpose TEXT NOT NULL CHECK (purpose IN ('verify','reset')),
    code_hash TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    used INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    last_sent_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS rate_limits (
    bucket TEXT NOT NULL,
    key TEXT NOT NULL,
    failures INTEGER NOT NULL DEFAULT 0,
    first_failure_at TEXT,
    locked_until TEXT,
    PRIMARY KEY (bucket, key)
);

CREATE INDEX IF NOT EXISTS idx_scholarships_deadline ON scholarships(deadline);
CREATE INDEX IF NOT EXISTS idx_documents_user ON documents(user_id);
CREATE INDEX IF NOT EXISTS idx_applications_user ON applications(user_id);
CREATE INDEX IF NOT EXISTS idx_applications_scholarship ON applications(scholarship_id);
CREATE INDEX IF NOT EXISTS idx_applications_status ON applications(status);
CREATE INDEX IF NOT EXISTS idx_history_application ON status_history(application_id);
CREATE INDEX IF NOT EXISTS idx_logs_created ON activity_logs(created_at);
CREATE INDEX IF NOT EXISTS idx_logs_user ON activity_logs(user_id);
CREATE INDEX IF NOT EXISTS idx_logs_action ON activity_logs(action);
CREATE INDEX IF NOT EXISTS idx_notifications_user ON notifications(user_id, is_read);
CREATE INDEX IF NOT EXISTS idx_resets_user ON password_resets(user_id);
CREATE INDEX IF NOT EXISTS idx_pcr_user_status ON profile_change_requests(user_id, status);
CREATE INDEX IF NOT EXISTS idx_otps_user_purpose ON email_otps(user_id, purpose);
CREATE INDEX IF NOT EXISTS idx_profile_fields_section ON profile_fields(section, sort_order);
"""


def _seed_profile_fields(db):
    from common.constants import CATEGORIES, GENDERS, EDUCATION_LEVELS, INDIAN_STATES
    defaults = [
        # (key, label, section, type, options, is_core, is_required, sort_order, help_text)
        ("full_name", "Full name", "personal", "text", None, 0, 0, 10, "Legal name as on certificates"),
        ("dob", "Date of birth", "personal", "date", None, 1, 1, 20, "Used for age eligibility rules"),
        ("gender", "Gender", "personal", "select", list(GENDERS), 1, 1, 30, "Used for gender-specific scholarships"),
        ("category", "Category", "personal", "select", list(CATEGORIES), 1, 1, 40, "Reservation / social category"),
        ("phone", "Phone number", "personal", "text", None, 0, 0, 50, "10-digit Indian mobile number"),
        ("state", "State / UT", "personal", "select", list(INDIAN_STATES), 1, 1, 60, "State or Union Territory of domicile"),
        ("pincode", "Pincode", "personal", "text", None, 0, 0, 70, "6-digit postal code"),
        ("address", "Address", "personal", "text", None, 0, 0, 80, "Residential address"),
        ("family_income", "Annual family income (₹)", "personal", "number", None, 1, 1, 90, "Total annual household income in INR"),
        ("has_disability", "Person with disability", "personal", "checkbox", None, 0, 0, 100, "Check if eligible under disability quota"),
        ("education_level", "Education level", "academic", "select", list(EDUCATION_LEVELS), 1, 1, 10, "Current level of study"),
        ("institution", "Institution", "academic", "text", None, 0, 0, 20, "School, college, or university name"),
        ("course", "Course / Stream", "academic", "text", None, 0, 0, 30, "Degree, diploma, or stream"),
        ("current_year", "Current year of study", "academic", "number", None, 0, 0, 40, "1 or higher"),
        ("percentage", "Academic percentage (%)", "academic", "number", None, 1, 1, 50, "Latest percentage or equivalent (0–100)"),
    ]
    for key, label, sec, ftype, opts, is_core, is_req, order, help_text in defaults:
        db.execute(
            """INSERT OR IGNORE INTO profile_fields
               (key, label, section, type, options_json, is_core, is_required, is_active, sort_order, help_text)
               VALUES (?,?,?,?,?,?,?,1,?,?)""",
            (key, label, sec, ftype, json.dumps(opts) if opts else None, is_core, is_req, order, help_text),
        )


def _add_column_if_missing(db, table, column, definition):
    cols = {r["name"] for r in db.execute(f"PRAGMA table_info({table})").fetchall()}
    if column not in cols:
        db.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


def _migrate_v1_reapply_count(db):
    _add_column_if_missing(db, "applications", "reapply_count", "INTEGER NOT NULL DEFAULT 0")


def _migrate_v2_ist_timestamps(db):
    """Convert any existing UTC ('+00:00', 'Z', or naive UTC) timestamps to IST ('+05:30')."""
    targets = (
        ("activity_logs", "id", ("created_at",)),
        ("notifications", "id", ("created_at",)),
        ("status_history", "id", ("changed_at",)),
        ("applications", "id", ("created_at", "submitted_at", "updated_at")),
        ("documents", "id", ("uploaded_at", "reviewed_at")),
        ("password_resets", "id", ("expires_at", "created_at")),
        ("users", "id", ("created_at",)),
        ("scholarships", "id", ("created_at",)),
    )
    existing_tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    for table, pk, cols in targets:
        if table not in existing_tables:
            continue
        col_list = ", ".join(cols)
        rows = db.execute(f"SELECT {pk}, {col_list} FROM {table}").fetchall()
        for r in rows:
            updates = {}
            for col in cols:
                old = r[col]
                if not old:
                    continue
                new = to_ist_iso(old)
                if new != old:
                    updates[col] = new
            if updates:
                sets = ", ".join(f"{k}=?" for k in updates)
                db.execute(f"UPDATE {table} SET {sets} WHERE {pk}=?", list(updates.values()) + [r[pk]])
    if "bookmarks" in existing_tables:
        rows = db.execute("SELECT user_id, scholarship_id, created_at FROM bookmarks").fetchall()
        for r in rows:
            old = r["created_at"]
            new = to_ist_iso(old)
            if new != old:
                db.execute(
                    "UPDATE bookmarks SET created_at=? WHERE user_id=? AND scholarship_id=?",
                    (new, r["user_id"], r["scholarship_id"]),
                )


def _migrate_v3_personal_pincode(db):
    _add_column_if_missing(db, "personal_info", "pincode", "TEXT")


def _migrate_v4_profile_locks(db):
    _add_column_if_missing(db, "users", "personal_locked", "INTEGER NOT NULL DEFAULT 0")
    _add_column_if_missing(db, "users", "academic_locked", "INTEGER NOT NULL DEFAULT 0")
    _add_column_if_missing(db, "users", "personal_unlocked_until", "TEXT")
    _add_column_if_missing(db, "users", "academic_unlocked_until", "TEXT")


def _migrate_v5_profile_fields_seed(db):
    _seed_profile_fields(db)


def _migrate_v6_email_verification(db):
    cols = {r["name"] for r in db.execute("PRAGMA table_info(users)").fetchall()}
    had_col = "email_verified" in cols
    _add_column_if_missing(db, "users", "email_verified", "INTEGER NOT NULL DEFAULT 0")
    _add_column_if_missing(db, "users", "email_verified_at", "TEXT")
    if not had_col:
        # Existing accounts created before OTP verification are migrated as verified (Assumption A5).
        now = now_ist()
        db.execute("UPDATE users SET email_verified=1, email_verified_at=? WHERE email_verified=0", (now,))


MIGRATIONS = (
    (1, "applications_reapply_count", _migrate_v1_reapply_count),
    (2, "ist_timestamps", _migrate_v2_ist_timestamps),
    (3, "personal_pincode", _migrate_v3_personal_pincode),
    (4, "profile_locks", _migrate_v4_profile_locks),
    (5, "seed_profile_fields", _migrate_v5_profile_fields_seed),
    (6, "email_verification_existing_users", _migrate_v6_email_verification),
)


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"], timeout=15.0)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
        g.db.execute("PRAGMA busy_timeout = 5000")
    return g.db


def close_db(e=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = get_db()
    # Enable WAL mode for better concurrency in production SQLite
    try:
        db.execute("PRAGMA journal_mode = WAL")
    except sqlite3.OperationalError:
        pass
    db.executescript(SCHEMA)
    # Apply ordered, idempotent migrations
    applied = {r["version"] for r in db.execute("SELECT version FROM schema_version").fetchall()}
    for ver, name, fn in MIGRATIONS:
        if ver in applied:
            continue
        fn(db)
        db.execute(
            "INSERT OR IGNORE INTO schema_version(version, name, applied_at) VALUES (?,?,?)",
            (ver, name, now_ist()),
        )
    # Always ensure built-in profile fields exist
    _seed_profile_fields(db)
    db.commit()
