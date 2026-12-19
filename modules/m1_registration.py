"""Module 1: Student Registration & Email OTP Verification (Phase 4 & Phase 8)."""
import re
import sqlite3
from flask import Blueprint, request, jsonify
from werkzeug.security import generate_password_hash
from common.auth_utils import validate_password
from common.db import get_db
from common.logger import log_event
from common.otp import can_send_otp, issue_otp, verify_otp
from common.rate_limit import make_key, is_locked, record_failure, clear_failures
from common.time_utils import now_ist

bp = Blueprint("registration", __name__, url_prefix="/api")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
GENERIC_VERIFY_MSG = "If an unverified account matches that email, a 6-digit verification code has been sent."


@bp.post("/register")
def register():
    d = request.get_json(silent=True) or {}
    name = d.get("name")
    email = d.get("email")
    password = d.get("password") or ""
    if not isinstance(name, str) or not isinstance(email, str):
        return jsonify(error="Valid name and email are required"), 400
    name = name.strip()
    email = email.strip().lower()
    if not name or len(name) > 120 or not EMAIL_RE.match(email):
        return jsonify(error="Valid name and email are required"), 400
    pw_errors = validate_password(password)
    if pw_errors:
        return jsonify(error="Password does not meet policy: " + "; ".join(pw_errors), errors=pw_errors), 400

    db = get_db()
    now = now_ist()
    try:
        cur = db.execute(
            """INSERT INTO users(name,email,password_hash,role,email_verified,created_at)
               VALUES (?,?,?,'student',0,?)""",
            (name, email, generate_password_hash(password), now),
        )
        uid = cur.lastrowid
        log_event(
            db, "student_registered", "user", uid,
            f"Registered student {email} (awaiting email verification)",
            user={"id": uid, "email": email, "role": "student"},
        )
        db.commit()
    except sqlite3.IntegrityError:
        return jsonify(error="Email already registered"), 409

    issue_otp(db, uid, email, "verify")
    log_event(
        db, "otp_sent", "email_otp", uid, "Sent email verification OTP",
        user={"id": uid, "email": email, "role": "student"}, commit=True,
    )
    return jsonify(
        message="Registration successful. Please verify your email with the 6-digit code sent to you.",
        user_id=uid,
        email=email,
        verification_required=True,
    ), 201


@bp.post("/verify-email/request")
def verify_email_request():
    d = request.get_json(silent=True) or {}
    email = d.get("email")
    if not isinstance(email, str) or not EMAIL_RE.match(email.strip()):
        return jsonify(error="A valid email address is required"), 400
    email = email.strip().lower()
    db = get_db()
    rl_key = make_key(email)
    if is_locked(db, "otp_resend", rl_key):
        return jsonify(error="Too many requests. Please try again later."), 429

    user = db.execute(
        "SELECT id, email, role, email_verified FROM users WHERE email=?", (email,)
    ).fetchone()
    if not user or user["email_verified"]:
        # SEC-6: identical response whether account exists or is already verified
        return jsonify(message=GENERIC_VERIFY_MSG)

    ok, err, retry_after = can_send_otp(db, user["id"], "verify")
    if not ok:
        record_failure(db, "otp_resend", rl_key, max_failures=5, window_min=15, lock_min=15)
        return jsonify(error=err, retry_after=retry_after), 429

    issue_otp(db, user["id"], user["email"], "verify")
    log_event(db, "otp_resent", "email_otp", user["id"], "Resent email verification OTP", user=user, commit=True)
    return jsonify(message=GENERIC_VERIFY_MSG, cooldown_seconds=60)


@bp.post("/verify-email/confirm")
def verify_email_confirm():
    d = request.get_json(silent=True) or {}
    email = d.get("email")
    code = d.get("code")
    if not isinstance(email, str) or not isinstance(code, str):
        return jsonify(error="Email and 6-digit code are required"), 400
    email = email.strip().lower()
    code = code.strip()
    if not email or not code:
        return jsonify(error="Email and 6-digit code are required"), 400

    db = get_db()
    rl_key = make_key(email)
    if is_locked(db, "otp_verify", rl_key):
        return jsonify(error="Too many failed attempts. Please try again later."), 429

    user = db.execute(
        "SELECT id, email, role, email_verified FROM users WHERE email=?", (email,)
    ).fetchone()
    if not user:
        record_failure(db, "otp_verify", rl_key)
        return jsonify(error="Invalid or expired code"), 400
    if user["email_verified"]:
        return jsonify(message="Email is already verified. You can sign in.")

    ok, err = verify_otp(db, user["id"], "verify", code)
    if not ok:
        record_failure(db, "otp_verify", rl_key)
        log_event(db, "otp_verify_failed", "email_otp", user["id"], "Invalid/expired verification OTP", user=user, commit=True)
        return jsonify(error=err), 400

    clear_failures(db, "otp_verify", rl_key)
    now = now_ist()
    db.execute(
        "UPDATE users SET email_verified=1, email_verified_at=? WHERE id=?",
        (now, user["id"]),
    )
    log_event(db, "email_verified", "user", user["id"], f"Email verified for {email}", user=user, commit=True)
    return jsonify(message="Email verified successfully! You can now sign in.")
