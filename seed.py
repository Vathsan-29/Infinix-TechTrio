"""Seed sample scholarships and optionally create an admin user:  python seed.py

Reads ADMIN_EMAIL and ADMIN_PASSWORD from the environment (no hardcoded credentials).
If ADMIN_PASSWORD is not set when creating the initial admin, a strong random password
is generated and printed once.
"""
import os
import secrets
import string
from werkzeug.security import generate_password_hash
from app import create_app
from common.auth_utils import validate_password
from common.constants import PASSWORD_SPECIALS
from common.db import get_db
from common.time_utils import now_ist


def _generate_strong_password(length=16):
    alphabet = string.ascii_letters + string.digits + PASSWORD_SPECIALS
    while True:
        pw = (
            secrets.choice(string.ascii_uppercase)
            + secrets.choice(string.ascii_lowercase)
            + secrets.choice(string.digits)
            + secrets.choice(PASSWORD_SPECIALS)
            + "".join(secrets.choice(alphabet) for _ in range(length - 4))
        )
        if not validate_password(pw):
            return pw


def main():
    os.environ.setdefault("APP_ENV", "development")
    app = create_app()
    with app.app_context():
        db = get_db()
        admin_email = (os.environ.get("ADMIN_EMAIL") or "admin@example.com").strip().lower()
        existing_admin = db.execute("SELECT id FROM users WHERE email=?", (admin_email,)).fetchone()
        generated_pw = None

        if not existing_admin:
            admin_pw = os.environ.get("ADMIN_PASSWORD") or ""
            if admin_pw:
                errs = validate_password(admin_pw)
                if errs:
                    raise SystemExit("ADMIN_PASSWORD does not meet policy: " + "; ".join(errs))
            else:
                admin_pw = _generate_strong_password()
                generated_pw = admin_pw
            now = now_ist()
            db.execute(
                """INSERT INTO users(name,email,password_hash,role,email_verified,email_verified_at,created_at)
                   VALUES (?,?,?,'admin',1,?,?)""",
                ("Admin", admin_email, generate_password_hash(admin_pw), now, now),
            )

        if not db.execute("SELECT 1 FROM scholarships").fetchone():
            samples = [
                ("Merit Excellence Scholarship", "State Govt", "For high scorers", 50000, "2027-12-31",
                 (75, None, None, None, None, None, "Undergraduate,Postgraduate", None, 0)),
                ("Low Income Support Grant", "Foundation", "For low-income families", 30000, "2027-10-31",
                 (50, 250000, None, None, None, None, None, None, 0)),
                ("SC/ST Higher Education Award", "Central Govt", "Category-based", 75000, "2027-11-30",
                 (60, 800000, None, None, "SC,ST", None, None, None, 0)),
            ]
            now = now_ist()
            for name, prov, desc, amt, dl, c in samples:
                cur = db.execute(
                    "INSERT INTO scholarships(name,provider,description,amount,deadline,created_at) VALUES (?,?,?,?,?,?)",
                    (name, prov, desc, amt, dl, now),
                )
                db.execute(
                    """INSERT INTO eligibility_criteria(scholarship_id,min_percentage,max_family_income,
                        min_age,max_age,allowed_categories,allowed_genders,allowed_levels,allowed_states,requires_disability)
                        VALUES (?,?,?,?,?,?,?,?,?,?)""",
                    (cur.lastrowid, *c),
                )
                db.executemany(
                    "INSERT INTO scholarship_documents(scholarship_id,doc_type) VALUES (?,?)",
                    [(cur.lastrowid, t) for t in ("marksheet", "income_certificate")],
                )
        db.commit()

        if generated_pw:
            print(f"Seeded. Initial admin created: {admin_email} / {generated_pw} (save this password now; it will not be shown again).")
        elif existing_admin:
            print(f"Seeded. Existing admin retained: {admin_email}.")
        else:
            print(f"Seeded. Admin account created: {admin_email}.")


if __name__ == "__main__":
    main()
