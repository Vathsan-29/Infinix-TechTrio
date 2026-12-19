"""Comprehensive tests for Phases 1–9: bug fixes, security hardening, password policy,
IST migration, OTP verification, rate limiting, profile lock/requests, required documents,
dynamic profile fields, pagination, and security headers."""
import io
import os
import shutil
import sqlite3
import sys
import tempfile
import unittest
from datetime import timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from werkzeug.security import generate_password_hash  # noqa: E402
from app import create_app  # noqa: E402
import config  # noqa: E402
from common.auth_utils import validate_password  # noqa: E402
from common.mailer import OUTBOX, clear_outbox  # noqa: E402
from common.time_utils import now_ist, now_ist_dt, to_ist_iso  # noqa: E402

PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"


class HardeningAndFeaturesTests(unittest.TestCase):
    def setUp(self):
        clear_outbox()
        self.tmp = tempfile.mkdtemp()
        self.dbpath = os.path.join(self.tmp, "t.db")
        self.up = os.path.join(self.tmp, "uploads")
        self.app = create_app(database=self.dbpath, upload_folder=self.up, testing=True, email_backend="memory")
        self.admin = self.app.test_client()
        self.stu = self.app.test_client()
        self._add_user("Admin", "admin@x.com", "Admin@1234", "admin", verified=1)
        self.assertEqual(self.admin.post("/api/login", json={"email": "admin@x.com", "password": "Admin@1234"}).status_code, 200)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _add_user(self, name, email, pw, role, verified=1):
        con = sqlite3.connect(self.dbpath)
        con.execute(
            "INSERT INTO users(name,email,password_hash,role,email_verified,created_at) VALUES (?,?,?,?,?,?)",
            (name, email, generate_password_hash(pw), role, verified, now_ist()),
        )
        con.commit()
        con.close()

    def _sql(self, q, args=()):
        con = sqlite3.connect(self.dbpath)
        con.execute(q, args)
        con.commit()
        con.close()

    def _register_and_verify(self, client, email="s@x.com", pw="Student@123", name="Student One"):
        r = client.post("/api/register", json={"name": name, "email": email, "password": pw})
        self.assertEqual(r.status_code, 201, r.get_json())
        self.assertTrue(r.get_json()["verification_required"])
        code = [m["code"] for m in OUTBOX if m["to"] == email.lower() and m["purpose"] == "verify"][-1]
        self.assertEqual(client.post("/api/verify-email/confirm", json={"email": email, "code": code}).status_code, 200)
        self.assertEqual(client.post("/api/login", json={"email": email, "password": pw}).status_code, 200)

    def test_secret_key_required_outside_development(self):
        old_env = os.environ.get("APP_ENV")
        old_key = os.environ.get("SECRET_KEY")
        try:
            os.environ["APP_ENV"] = "production"
            os.environ.pop("SECRET_KEY", None)
            with self.assertRaises(RuntimeError):
                config.resolve_secret_key(testing=False)
            os.environ["APP_ENV"] = "development"
            self.assertTrue(len(config.resolve_secret_key(testing=False)) >= 32)
        finally:
            if old_env is None:
                os.environ.pop("APP_ENV", None)
            else:
                os.environ["APP_ENV"] = old_env
            if old_key is None:
                os.environ.pop("SECRET_KEY", None)
            else:
                os.environ["SECRET_KEY"] = old_key

    def test_security_headers_origin_check_and_health(self):
        r = self.stu.get("/health")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json()["database"], "ok")
        self.assertEqual(r.headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(r.headers.get("X-Frame-Options"), "DENY")
        self.assertEqual(r.headers.get("Referrer-Policy"), "same-origin")
        self.assertIn("default-src 'self'", r.headers.get("Content-Security-Policy", ""))
        self.assertNotIn("unsafe-inline", r.headers.get("Content-Security-Policy", ""))

        # SEC-9: cross-origin state-changing request is blocked
        bad = self.stu.post("/api/login", json={"email": "x@y.com", "password": "pw"},
                            headers={"Origin": "https://evil.example"})
        self.assertEqual(bad.status_code, 403)

    def test_password_policy(self):
        self.assertTrue(validate_password("short"))
        self.assertTrue(validate_password("alllowercase@1"))
        self.assertTrue(validate_password("ALLUPPERCASE@1"))
        self.assertTrue(validate_password("NoDigits@Here"))
        self.assertTrue(validate_password("NoSpecials123"))
        self.assertTrue(validate_password("A" * 129 + "a1@"))
        self.assertEqual(validate_password("Student@123"), [])
        self.assertEqual(self.stu.post("/api/register", json={
            "name": "Weak", "email": "weak@x.com", "password": "password123"
        }).status_code, 400)

    def test_ist_conversion_and_migration(self):
        self.assertEqual(to_ist_iso("2026-01-10T10:00:00+00:00"), "2026-01-10T15:30:00+05:30")
        self.assertTrue(now_ist().endswith("+05:30"))
        # Simulate legacy DB row with +00:00 timestamp and re-run migration logic
        con = sqlite3.connect(self.dbpath)
        con.execute("INSERT INTO activity_logs(action, created_at) VALUES ('legacy_utc', '2026-05-01T00:00:00+00:00')")
        con.execute("DELETE FROM schema_version WHERE version=2")
        con.commit()
        con.close()
        from common.db import init_db
        with self.app.app_context():
            init_db()
        con = sqlite3.connect(self.dbpath)
        ts = con.execute("SELECT created_at FROM activity_logs WHERE action='legacy_utc'").fetchone()[0]
        con.close()
        self.assertEqual(ts, "2026-05-01T05:30:00+05:30")

    def test_otp_flow_cooldown_expiry_and_no_enumeration(self):
        r = self.stu.post("/api/register", json={"name": "O", "email": "otp@x.com", "password": "Student@123"})
        self.assertEqual(r.status_code, 201)
        self.assertNotIn("code", r.get_json())
        # Unverified cannot log in
        login_res = self.stu.post("/api/login", json={"email": "otp@x.com", "password": "Student@123"})
        self.assertEqual(login_res.status_code, 403)
        self.assertEqual(login_res.get_json()["code"], "email_not_verified")

        # Cooldown blocks immediate resend
        resend = self.stu.post("/api/verify-email/request", json={"email": "otp@x.com"})
        self.assertEqual(resend.status_code, 429)

        # Wrong OTP rejected
        self.assertEqual(self.stu.post("/api/verify-email/confirm", json={"email": "otp@x.com", "code": "000000"}).status_code, 400)

        # Expired OTP rejected
        self._sql("UPDATE email_otps SET expires_at=?", ((now_ist_dt() - timedelta(minutes=5)).isoformat(timespec="seconds"),))
        code = [m["code"] for m in OUTBOX if m["to"] == "otp@x.com"][-1]
        self.assertEqual(self.stu.post("/api/verify-email/confirm", json={"email": "otp@x.com", "code": code}).status_code, 400)

        # Unknown email forgot-password returns identical generic response (no code, no leak)
        r_unk = self.stu.post("/api/forgot-password/request", json={"email": "nobody@x.com"})
        r_real = self.stu.post("/api/forgot-password/request", json={"email": "otp@x.com"})
        self.assertEqual(r_unk.status_code, 200)
        self.assertEqual(r_real.status_code, 200)
        self.assertEqual(r_unk.get_json()["message"], r_real.get_json()["message"])
        self.assertNotIn("demo_reset_code", r_real.get_json())

    def test_login_rate_limiting_lockout(self):
        self._register_and_verify(self.stu, "lock@x.com")
        c = self.app.test_client()
        for _ in range(5):
            self.assertEqual(c.post("/api/login", json={"email": "lock@x.com", "password": "Wrong@123"}).status_code, 401)
        r = c.post("/api/login", json={"email": "lock@x.com", "password": "Student@123"})
        self.assertEqual(r.status_code, 429)

    def test_profile_partial_update_validation_lock_and_change_requests(self):
        self._register_and_verify(self.stu, "prof@x.com")
        # Invalid phone/state/pincode
        self.assertEqual(self.stu.put("/api/profile/personal", json={"phone": "12345"}).status_code, 400)
        self.assertEqual(self.stu.put("/api/profile/personal", json={"state": "Atlantis"}).status_code, 400)
        self.assertEqual(self.stu.put("/api/profile/personal", json={"pincode": "12"}).status_code, 400)
        # First valid save locks the section
        r = self.stu.put("/api/profile/personal", json={
            "full_name": "Priya", "phone": "9876543210", "pincode": "600001",
            "state": "Tamil Nadu", "family_income": 200000,
        })
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.get_json()["locked"])
        # Direct PUT now returns 403 profile_locked
        locked = self.stu.put("/api/profile/personal", json={"family_income": 150000})
        self.assertEqual(locked.status_code, 403)
        self.assertEqual(locked.get_json()["code"], "profile_locked")

        # Change request -> only one Pending allowed -> admin approves -> partial edit preserves omitted fields -> re-locks
        rq = self.stu.post("/api/profile/change-requests", json={"section": "personal", "reason": "Income changed"})
        self.assertEqual(rq.status_code, 201)
        rid = rq.get_json()["id"]
        self.assertEqual(self.stu.post("/api/profile/change-requests", json={"section": "academic", "reason": "Another one"}).status_code, 409)
        self.assertEqual(self.admin.post(f"/api/admin/profile-requests/{rid}/decide", json={"decision": "approve", "note": "OK"}).status_code, 200)
        # Partial update only changes family_income; phone/state/pincode remain!
        self.assertEqual(self.stu.put("/api/profile/personal", json={"family_income": 275000}).status_code, 200)
        saved = self.stu.get("/api/profile/personal").get_json()
        self.assertEqual(saved["family_income"], 275000.0)
        self.assertEqual(saved["phone"], "9876543210")
        self.assertEqual(saved["pincode"], "600001")
        # Re-locked after save!
        self.assertEqual(self.stu.put("/api/profile/personal", json={"family_income": 100000}).status_code, 403)

    def test_required_documents_rule_bulk_verify_and_presets(self):
        self._register_and_verify(self.stu, "doc@x.com")
        self.stu.put("/api/profile/personal", json={"dob": "2004-01-01", "gender": "Female", "category": "OBC", "state": "Tamil Nadu", "family_income": 100000})
        self.stu.put("/api/profile/academic", json={"education_level": "Undergraduate", "percentage": 85})
        sid = self.admin.post("/api/admin/scholarships", json={"name": "NeedMark", "amount": 10000, "deadline": "2099-12-31"}).get_json()["id"]
        self.admin.put(f"/api/admin/scholarships/{sid}/required-documents", json={"doc_types": ["marksheet"]})

        reqs = self.stu.get("/api/documents/requirements").get_json()
        self.assertEqual([x["doc_type"] for x in reqs], ["marksheet"])
        # Non-required type blocked with 403 doc_type_not_required
        bad = self.stu.post("/api/documents", data={"doc_type": "photo", "file": (io.BytesIO(PDF), "p.pdf")}, content_type="multipart/form-data")
        self.assertEqual(bad.status_code, 403)
        self.assertEqual(bad.get_json()["code"], "doc_type_not_required")
        # Required type allowed
        ok = self.stu.post("/api/documents", data={"doc_type": "marksheet", "file": (io.BytesIO(PDF), "m.pdf")}, content_type="multipart/form-data")
        self.assertEqual(ok.status_code, 201)
        # Bulk verify + presets
        self.assertTrue(len(self.admin.get("/api/verification/reject-presets").get_json()) >= 3)
        bv = self.admin.post("/api/verification/bulk-verify", json={}).get_json()
        self.assertEqual(len(bv["verified_ids"]), 1)

    def test_profile_fields_config_and_criteria_guard(self):
        self._register_and_verify(self.stu, "pf@x.com")
        sid = self.admin.post("/api/admin/scholarships", json={"name": "Merit", "deadline": "2099-12-31"}).get_json()["id"]
        self.admin.put(f"/api/admin/scholarships/{sid}/criteria", json={"min_percentage": 75})

        fields = self.admin.get("/api/admin/profile-fields").get_json()
        pct = next(f for f in fields if f["key"] == "percentage")
        # Guard blocks making criteria-referenced field optional or inactive
        g1 = self.admin.put(f"/api/admin/profile-fields/{pct['id']}", json={"is_required": False})
        self.assertEqual(g1.status_code, 400)
        self.assertEqual(g1.get_json()["code"], "field_in_use_by_criteria")
        g2 = self.admin.put(f"/api/admin/profile-fields/{pct['id']}", json={"is_active": False})
        self.assertEqual(g2.status_code, 400)

        # Create custom field and save value -> admin sees it, delete deactivates instead of hard-deleting
        cf = self.admin.post("/api/admin/profile-fields", json={
            "key": "bank_ifsc", "label": "Bank IFSC", "section": "personal", "type": "text", "is_required": True,
        })
        self.assertEqual(cf.status_code, 201)
        fid = cf.get_json()["id"]
        self.stu.put("/api/profile/personal", json={"full_name": "P", "custom_fields": {"bank_ifsc": "SBIN0001234"}})
        stu_id = self.admin.get("/api/admin/students").get_json()[0]["id"]
        detail = self.admin.get(f"/api/admin/students/{stu_id}").get_json()
        self.assertTrue(any(x["key"] == "bank_ifsc" and x["value"] == "SBIN0001234" for x in detail["custom_fields"]))
        # Delete field with stored value -> deactivates
        dres = self.admin.delete(f"/api/admin/profile-fields/{fid}").get_json()
        self.assertTrue(dres["deactivated"])

    def test_bug8_bug10_bug11_bug13_and_pagination(self):
        # BUG-11: non-string name -> 400 (not 500)
        self.assertEqual(self.admin.post("/api/admin/scholarships", json={"name": 12345}).status_code, 400)
        self.assertEqual(self.admin.post("/api/admin/scholarships", json={"name": ["bad"]}).status_code, 400)

        self._register_and_verify(self.stu, "b@x.com")
        self.stu.put("/api/profile/personal", json={"dob": "2004-01-01", "gender": "Female", "category": "OBC", "state": "Tamil Nadu", "family_income": 100000})
        self.stu.put("/api/profile/academic", json={"education_level": "Undergraduate", "percentage": 85})
        sid = self.admin.post("/api/admin/scholarships", json={"name": "GrantX", "amount": 5000, "deadline": "2099-12-31"}).get_json()["id"]
        aid = self.stu.post(f"/api/applications/{sid}/submit").get_json()["application_id"]

        # BUG-8: deactivate scholarship -> student who applied can still read detail/readiness/eligibility
        self.admin.put(f"/api/admin/scholarships/{sid}", json={"is_active": False})
        self.assertEqual(self.stu.get(f"/api/scholarships/{sid}").status_code, 200)
        self.assertEqual(self.stu.get(f"/api/eligibility/check/{sid}").status_code, 200)
        self.assertEqual(self.stu.get(f"/api/applications/{sid}/readiness").status_code, 200)

        # BUG-10: approve inactive scholarship requires override_reason
        no_ov = self.admin.post(f"/api/approval/{aid}/decide", json={"decision": "approve"})
        self.assertEqual(no_ov.status_code, 400)
        self.assertTrue(no_ov.get_json()["override_required"])
        with_ov = self.admin.post(f"/api/approval/{aid}/decide", json={"decision": "approve", "override_reason": "Board exception"})
        self.assertEqual(with_ov.status_code, 200)

        # BUG-13: no duplicate notification_created audit rows
        logs = self.admin.get("/api/admin/logs").get_json()
        self.assertNotIn("notification_created", logs["actions"])

        # R4: dashboard totals omit logs count
        dash = self.admin.get("/api/admin/dashboard").get_json()
        self.assertNotIn("logs", dash["totals"])

        # Pagination shape compatibility
        self.assertIsInstance(self.admin.get("/api/admin/students").get_json(), list)
        pg = self.admin.get("/api/admin/students?page=1&per_page=10").get_json()
        self.assertIn("items", pg)
        self.assertEqual(pg["page"], 1)
        self.assertEqual(pg["total"], 1)


if __name__ == "__main__":
    unittest.main()
