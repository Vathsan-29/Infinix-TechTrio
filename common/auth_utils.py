"""The ONE authentication helper used by every module.

Session holds only `user_id`. The user (and role) is re-read from the database
on each request, so a deleted user or a changed role takes effect immediately
instead of living on in a stale cookie.
"""
from functools import wraps
from flask import g, jsonify, session, redirect, request
from common.db import get_db
from common.constants import PASSWORD_SPECIALS, PASSWORD_MIN_LENGTH, PASSWORD_MAX_LENGTH


def validate_password(pw) -> list[str]:
    """Return a list of unmet password policy rules (empty list = valid password)."""
    if not isinstance(pw, str):
        return ["Password must be text"]
    errors = []
    if len(pw) < PASSWORD_MIN_LENGTH:
        errors.append(f"At least {PASSWORD_MIN_LENGTH} characters")
    if len(pw) > PASSWORD_MAX_LENGTH:
        errors.append(f"At most {PASSWORD_MAX_LENGTH} characters")
    if not any(c.isupper() for c in pw):
        errors.append("At least one uppercase letter (A-Z)")
    if not any(c.islower() for c in pw):
        errors.append("At least one lowercase letter (a-z)")
    if not any(c.isdigit() for c in pw):
        errors.append("At least one digit (0-9)")
    if not any(c in PASSWORD_SPECIALS for c in pw):
        errors.append(f"At least one special character ({PASSWORD_SPECIALS})")
    return errors


def current_user():
    """Return the logged-in user row (id, name, email, role, email_verified) or None."""
    if "current_user" not in g:
        user = None
        uid = session.get("user_id")
        if uid:
            user = get_db().execute(
                "SELECT id, name, email, role, email_verified, email_verified_at, "
                "personal_locked, academic_locked, personal_unlocked_until, academic_unlocked_until "
                "FROM users WHERE id=?", (uid,)).fetchone()
            if user is None:          # account no longer exists
                session.clear()
        g.current_user = user
    return g.current_user


def current_user_id():
    return current_user()["id"]


def login_required(f):
    @wraps(f)
    def wrapper(*a, **kw):
        if current_user() is None:
            return jsonify(error="Login required"), 401
        return f(*a, **kw)
    return wrapper


def admin_required(f):
    @wraps(f)
    def wrapper(*a, **kw):
        user = current_user()
        if user is None:
            return jsonify(error="Login required"), 401
        if user["role"] != "admin":
            return jsonify(error="Admin access required"), 403
        return f(*a, **kw)
    return wrapper


def page_login_required(f):
    """For HTML pages: send anonymous visitors to the login page instead of showing JSON."""
    @wraps(f)
    def wrapper(*a, **kw):
        if current_user() is None:
            return redirect(f"/login?next={request.path}")
        return f(*a, **kw)
    return wrapper


def page_admin_required(f):
    @wraps(f)
    def wrapper(*a, **kw):
        user = current_user()
        if user is None:
            return redirect(f"/login?next={request.path}")
        if user["role"] != "admin":
            return ("Admin access required. "
                    "<form method='post' action='/logout' style='display:inline'>"
                    "<button type='submit'>Log out</button></form> and sign in as an admin."), 403
        return f(*a, **kw)
    return wrapper
