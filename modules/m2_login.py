"""Module 2: Login / logout, change password, and OTP-based forgot-password recovery."""
from flask import Blueprint, request, jsonify, session, redirect, render_template_string
from werkzeug.security import check_password_hash, generate_password_hash
from common.auth_utils import login_required, current_user, validate_password
from common.constants import PASSWORD_SPECIALS
from common.db import get_db
from common.logger import log_event
from common.otp import can_send_otp, issue_otp, verify_otp
from common.profile_config import section_lock_state
from common.rate_limit import make_key, is_locked, record_failure, clear_failures

bp = Blueprint("login", __name__, url_prefix="/api")
GENERIC_RESET_MSG = "If an account matches that email, a 6-digit reset code has been sent."


@bp.post("/login")
def login():
    d = request.get_json(silent=True) or {}
    email = (d.get("email") or "").strip().lower() if isinstance(d.get("email"), str) else ""
    password = d.get("password") or ""
    db = get_db()
    rl_key = make_key(email)
    if is_locked(db, "login", rl_key):
        return jsonify(error="Too many failed attempts. Please try again later."), 429

    user = db.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
    if not user or not isinstance(password, str) or not check_password_hash(user["password_hash"], password):
        record_failure(db, "login", rl_key)
        log_event(
            db, "login_failed", "user", user["id"] if user else None,
            f"Failed sign-in attempt for {email or '(empty)'}", commit=True,
        )
        return jsonify(error="Invalid email or password"), 401

    if not user["email_verified"]:
        return jsonify(
            error="Please verify your email address before signing in.",
            code="email_not_verified",
            email=user["email"],
        ), 403

    clear_failures(db, "login", rl_key)
    session.clear()
    session["user_id"] = user["id"]      # role is NOT cached; it is read from the DB per request
    session.permanent = True
    log_event(db, "login_success", "user", user["id"], f"Signed in as {user['role']}", user=user, commit=True)
    return jsonify(message="Login successful", name=user["name"], role=user["role"])


@bp.post("/logout")
def logout():
    u = current_user()
    if u is not None:
        log_event(get_db(), "logout", "user", u["id"], "Signed out", user=u, commit=True)
    session.clear()
    return jsonify(message="Logged out")


@bp.get("/me")
@login_required
def me():
    u = current_user()
    p_lock = section_lock_state(u, "personal")
    a_lock = section_lock_state(u, "academic")
    return jsonify(
        id=u["id"],
        name=u["name"],
        email=u["email"],
        role=u["role"],
        email_verified=bool(u["email_verified"]),
        email_verified_at=u["email_verified_at"],
        personal_lock=p_lock,
        academic_lock=a_lock,
        password_specials=PASSWORD_SPECIALS,
    )


@bp.post("/change-password")
@login_required
def change_password():
    d = request.get_json(silent=True) or {}
    cur_pw = d.get("current_password") or ""
    new_pw = d.get("new_password") or ""
    confirm = d.get("confirm_password")
    if not cur_pw or not isinstance(cur_pw, str):
        return jsonify(error="Current password is required"), 400
    pw_errors = validate_password(new_pw)
    if pw_errors:
        return jsonify(error="Password does not meet policy: " + "; ".join(pw_errors), errors=pw_errors), 400
    if confirm is not None and new_pw != confirm:
        return jsonify(error="New passwords do not match"), 400
    if cur_pw == new_pw:
        return jsonify(error="New password must be different from current password"), 400
    db = get_db()
    u = current_user()
    row = db.execute("SELECT * FROM users WHERE id=?", (u["id"],)).fetchone()
    if not row or not check_password_hash(row["password_hash"], cur_pw):
        log_event(db, "password_change_failed", "user", u["id"], "Incorrect current password", user=u, commit=True)
        return jsonify(error="Current password is incorrect"), 401
    db.execute("UPDATE users SET password_hash=? WHERE id=?", (generate_password_hash(new_pw), u["id"]))
    log_event(db, "password_changed", "user", u["id"], "User changed password", user=u, commit=True)
    return jsonify(message="Password changed successfully")


@bp.post("/forgot-password/request")
def forgot_password_request():
    d = request.get_json(silent=True) or {}
    email = (d.get("email") or "").strip().lower() if isinstance(d.get("email"), str) else ""
    if not email:
        return jsonify(error="Email is required"), 400
    db = get_db()
    rl_key = make_key(email)
    if is_locked(db, "reset_request", rl_key):
        return jsonify(error="Too many requests. Please try again later."), 429

    user = db.execute("SELECT id, name, email, role FROM users WHERE email=?", (email,)).fetchone()
    if not user:
        # SEC-6: identical response whether account exists or not
        log_event(db, "password_reset_unknown_email", "user", None, "Reset requested for unknown email", commit=True)
        return jsonify(message=GENERIC_RESET_MSG)

    ok, _err, _wait = can_send_otp(db, user["id"], "reset")
    if not ok:
        record_failure(db, "reset_request", rl_key)
        # Keep response identical to prevent timing/existence oracle
        return jsonify(message=GENERIC_RESET_MSG)

    issue_otp(db, user["id"], user["email"], "reset")
    log_event(db, "password_reset_requested", "user", user["id"], "Password reset OTP sent", user=user, commit=True)
    # SEC-1: NEVER return the reset code in any API response.
    return jsonify(message=GENERIC_RESET_MSG)


@bp.post("/forgot-password/reset")
def forgot_password_reset():
    d = request.get_json(silent=True) or {}
    email = (d.get("email") or "").strip().lower() if isinstance(d.get("email"), str) else ""
    code = (d.get("code") or "").strip() if isinstance(d.get("code"), str) else ""
    new_pw = d.get("new_password") or ""
    if not email or not code:
        return jsonify(error="Email and reset code are required"), 400
    pw_errors = validate_password(new_pw)
    if pw_errors:
        return jsonify(error="Password does not meet policy: " + "; ".join(pw_errors), errors=pw_errors), 400

    db = get_db()
    rl_key = make_key(email)
    if is_locked(db, "reset_verify", rl_key):
        return jsonify(error="Too many failed attempts. Please try again later."), 429

    user = db.execute("SELECT id, email, role FROM users WHERE email=?", (email,)).fetchone()
    if not user:
        record_failure(db, "reset_verify", rl_key)
        return jsonify(error="Invalid or expired reset code"), 400

    ok, err = verify_otp(db, user["id"], "reset", code)
    if not ok:
        record_failure(db, "reset_verify", rl_key)
        log_event(db, "password_reset_failed", "user", user["id"], "Invalid/expired reset code entered", user=user, commit=True)
        return jsonify(error=err), 400

    clear_failures(db, "reset_verify", rl_key)
    db.execute("UPDATE users SET password_hash=? WHERE id=?", (generate_password_hash(new_pw), user["id"]))
    log_event(db, "password_reset_completed", "user", user["id"], "Password reset via OTP", user=user, commit=True)
    return jsonify(message="Password reset successful; you can now sign in")


LOGIN_PAGE = """
<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Fund MyFuture - Sign in</title>
<link rel="stylesheet" href="/static/style.css">
</head><body class="legacy-page">
<div class="card legacy-card">
  <h1>Fund MyFuture</h1>
  <p class="muted">Please sign in using the main application portal.</p>
  <a class="btn p" href="/app#/login">Open Sign In Portal</a>
</div>
</body></html>
"""

pages = Blueprint("login_pages", __name__)


@pages.get("/login")
def login_page():
    return render_template_string(LOGIN_PAGE)


@pages.post("/logout")
def logout_page():
    u = current_user()
    if u is not None:
        log_event(get_db(), "logout", "user", u["id"], "Signed out", user=u, commit=True)
    session.clear()
    return redirect("/app#/login")
