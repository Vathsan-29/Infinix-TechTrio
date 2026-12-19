"""Shared OTP lifecycle helpers for email verification and password reset (Phase 8)."""
import secrets
from datetime import datetime, timedelta
from werkzeug.security import generate_password_hash, check_password_hash
from common.time_utils import now_ist_dt
from common.mailer import send_otp_email

OTP_TTL_MINUTES = 10
OTP_MAX_ATTEMPTS = 5
OTP_RESEND_COOLDOWN_SECONDS = 60
OTP_MAX_PER_HOUR = 5


def can_send_otp(db, user_id: int, purpose: str) -> tuple[bool, str | None, int]:
    """Check cooldown (60s) and hourly cap (5/hour). Returns (ok, error_message, retry_after_sec)."""
    now_dt = now_ist_dt()
    latest = db.execute(
        "SELECT last_sent_at FROM email_otps WHERE user_id=? AND purpose=? ORDER BY id DESC LIMIT 1",
        (user_id, purpose),
    ).fetchone()
    if latest and latest["last_sent_at"]:
        try:
            elapsed = (now_dt - datetime.fromisoformat(latest["last_sent_at"])).total_seconds()
            if elapsed < OTP_RESEND_COOLDOWN_SECONDS:
                wait = max(1, int(OTP_RESEND_COOLDOWN_SECONDS - elapsed))
                return False, f"Please wait {wait}s before requesting another code.", wait
        except ValueError:
            pass
    hour_ago = (now_dt - timedelta(hours=1)).isoformat(timespec="seconds")
    sent_last_hour = db.execute(
        "SELECT COUNT(*) FROM email_otps WHERE user_id=? AND purpose=? AND created_at>=?",
        (user_id, purpose, hour_ago),
    ).fetchone()[0]
    if sent_last_hour >= OTP_MAX_PER_HOUR:
        return False, "Too many codes requested this hour. Please try again later.", 3600
    return True, None, 0


def issue_otp(db, user_id: int, email: str, purpose: str) -> bool:
    """Invalidate older unused codes, store a new hashed 6-digit OTP, and send via mailer."""
    now_dt = now_ist_dt()
    now_s = now_dt.isoformat(timespec="seconds")
    expires_s = (now_dt + timedelta(minutes=OTP_TTL_MINUTES)).isoformat(timespec="seconds")
    code = f"{secrets.randbelow(1_000_000):06d}"

    # Invalidate older unused codes for this user+purpose
    db.execute("UPDATE email_otps SET used=1 WHERE user_id=? AND purpose=? AND used=0", (user_id, purpose))
    db.execute(
        """INSERT INTO email_otps(user_id, purpose, code_hash, expires_at, attempts, used, created_at, last_sent_at)
           VALUES (?,?,?,?,0,0,?,?)""",
        (user_id, purpose, generate_password_hash(code), expires_s, now_s, now_s),
    )
    db.commit()
    return send_otp_email(email, purpose, code, expires_minutes=OTP_TTL_MINUTES)


def verify_otp(db, user_id: int, purpose: str, code: str) -> tuple[bool, str | None]:
    """Verify the latest unused OTP. Marks it used on success or increments attempts on failure."""
    code = (code or "").strip()
    if len(code) != 6 or not code.isdigit():
        return False, "Invalid or expired code"
    row = db.execute(
        "SELECT * FROM email_otps WHERE user_id=? AND purpose=? AND used=0 ORDER BY id DESC LIMIT 1",
        (user_id, purpose),
    ).fetchone()
    if not row:
        return False, "Invalid or expired code"
    if (row["attempts"] or 0) >= OTP_MAX_ATTEMPTS:
        db.execute("UPDATE email_otps SET used=1 WHERE id=?", (row["id"],))
        db.commit()
        return False, "Too many incorrect attempts; please request a new code"
    try:
        expired = datetime.fromisoformat(row["expires_at"]) < now_ist_dt()
    except ValueError:
        expired = True
    if expired:
        db.execute("UPDATE email_otps SET used=1 WHERE id=?", (row["id"],))
        db.commit()
        return False, "Code has expired; please request a new code"
    if not check_password_hash(row["code_hash"], code):
        new_attempts = (row["attempts"] or 0) + 1
        used = 1 if new_attempts >= OTP_MAX_ATTEMPTS else 0
        db.execute(
            "UPDATE email_otps SET attempts=?, used=? WHERE id=?",
            (new_attempts, used, row["id"]),
        )
        db.commit()
        if used:
            return False, "Too many incorrect attempts; please request a new code"
        return False, "Invalid or expired code"
    db.execute("UPDATE email_otps SET used=1 WHERE id=?", (row["id"],))
    return True, None
