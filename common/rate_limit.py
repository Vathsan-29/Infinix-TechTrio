"""DB-backed rate limiting and temporary lockout (safe across multiple workers)."""
from datetime import datetime, timedelta
from flask import request, has_request_context
from common.time_utils import now_ist_dt, now_ist

MAX_FAILURES = 5
WINDOW_MINUTES = 15
LOCKOUT_MINUTES = 15


def make_key(email: str) -> str:
    ip = (request.remote_addr or "unknown") if has_request_context() else "local"
    return f"{(email or '').strip().lower()}|{ip}"


def is_locked(db, bucket: str, key: str) -> bool:
    """Return True if this (bucket, key) is currently locked out."""
    row = db.execute(
        "SELECT locked_until FROM rate_limits WHERE bucket=? AND key=?", (bucket, key)
    ).fetchone()
    if not row or not row["locked_until"]:
        return False
    try:
        until = datetime.fromisoformat(row["locked_until"])
    except ValueError:
        return False
    if until > now_ist_dt():
        return True
    # Lock expired — clear it lazily
    db.execute(
        "UPDATE rate_limits SET failures=0, first_failure_at=NULL, locked_until=NULL WHERE bucket=? AND key=?",
        (bucket, key),
    )
    db.commit()
    return False


def record_failure(db, bucket: str, key: str, max_failures=MAX_FAILURES, window_min=WINDOW_MINUTES, lock_min=LOCKOUT_MINUTES) -> bool:
    """Increment failure count for (bucket, key). Returns True if lockout just triggered."""
    now_dt = now_ist_dt()
    now_s = now_dt.isoformat(timespec="seconds")
    row = db.execute(
        "SELECT failures, first_failure_at FROM rate_limits WHERE bucket=? AND key=?",
        (bucket, key),
    ).fetchone()

    failures = 1
    first_at = now_s
    if row and row["first_failure_at"]:
        try:
            prev_first = datetime.fromisoformat(row["first_failure_at"])
        except ValueError:
            prev_first = now_dt
        if now_dt - prev_first <= timedelta(minutes=window_min):
            failures = (row["failures"] or 0) + 1
            first_at = row["first_failure_at"]

    locked_until = None
    just_locked = False
    if failures >= max_failures:
        locked_until = (now_dt + timedelta(minutes=lock_min)).isoformat(timespec="seconds")
        just_locked = True

    db.execute(
        """INSERT INTO rate_limits(bucket, key, failures, first_failure_at, locked_until)
           VALUES (?,?,?,?,?)
           ON CONFLICT(bucket, key) DO UPDATE SET
           failures=excluded.failures,
           first_failure_at=excluded.first_failure_at,
           locked_until=excluded.locked_until""",
        (bucket, key, failures, first_at, locked_until),
    )
    db.commit()
    return just_locked


def clear_failures(db, bucket: str, key: str):
    db.execute("DELETE FROM rate_limits WHERE bucket=? AND key=?", (bucket, key))
    db.commit()
