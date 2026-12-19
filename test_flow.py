"""End-to-end smoke test:  python test_flow.py"""
import os
import tempfile
from werkzeug.security import generate_password_hash
from app import create_app
from common.db import get_db
from common.mailer import OUTBOX, clear_outbox

clear_outbox()
path = os.path.join(tempfile.mkdtemp(), "t.db")
app = create_app(path, testing=True, email_backend="memory")
with app.app_context():
    get_db().execute(
        "INSERT INTO users(name,email,password_hash,role,email_verified) VALUES ('A','a@x.com',?,'admin',1)",
        (generate_password_hash("Admin@1234"),),
    )
    get_db().commit()

admin, stu = app.test_client(), app.test_client()
assert admin.post("/api/login", json={"email": "a@x.com", "password": "Admin@1234"}).status_code == 200
sid = admin.post("/api/admin/scholarships", json={"name": "Test Grant", "amount": 1000, "deadline": "2099-01-01"}).json["id"]
assert admin.put(f"/api/admin/scholarships/{sid}/criteria",
                 json={"min_percentage": 70, "max_family_income": 300000, "allowed_categories": ["OBC", "SC"]}).status_code == 200

assert stu.post("/api/register", json={"name": "S", "email": "s@x.com", "password": "Student@123"}).status_code == 201
assert stu.post("/api/register", json={"name": "S", "email": "s@x.com", "password": "Student@123"}).status_code == 409
# Unverified student cannot log in
assert stu.post("/api/login", json={"email": "s@x.com", "password": "Student@123"}).status_code == 403
# Verify email via OTP
code = [m["code"] for m in OUTBOX if m["to"] == "s@x.com" and m["purpose"] == "verify"][-1]
assert stu.post("/api/verify-email/confirm", json={"email": "s@x.com", "code": code}).status_code == 200

assert stu.post("/api/login", json={"email": "s@x.com", "password": "wrong"}).status_code == 401
assert stu.post("/api/login", json={"email": "s@x.com", "password": "Student@123"}).status_code == 200
assert stu.post("/api/admin/scholarships", json={"name": "x"}).status_code == 403

r = stu.get(f"/api/eligibility/check/{sid}").json
assert not r["eligible"], r  # profile incomplete
assert stu.put("/api/profile/personal", json={"full_name": "S", "dob": "2003-05-01", "gender": "Female",
                                              "category": "OBC", "state": "Tamil Nadu", "family_income": 200000}).status_code == 200
assert stu.put("/api/profile/academic", json={"education_level": "Undergraduate", "institution": "X", "percentage": 82}).status_code == 200
# Profile is now locked -> direct PUT returns 403
assert stu.put("/api/profile/personal", json={"family_income": 900000}).status_code == 403

r = stu.get(f"/api/eligibility/check/{sid}").json
assert r["eligible"], r
assert len(stu.get("/api/eligibility/recommendations").json) == 1

# Student requests edit, admin approves, student edits once, re-locks
req = stu.post("/api/profile/change-requests", json={"section": "personal", "reason": "Income certificate updated"})
assert req.status_code == 201
rid = req.json["id"]
assert admin.post(f"/api/admin/profile-requests/{rid}/decide", json={"decision": "approve", "note": "Verified"}).status_code == 200
assert stu.put("/api/profile/personal", json={"family_income": 900000}).status_code == 200
assert stu.put("/api/profile/personal", json={"family_income": 100000}).status_code == 403  # re-locked!
assert not stu.get(f"/api/eligibility/check/{sid}").json["eligible"]
assert len(stu.get("/api/scholarships").json) == 1
print("All tests passed")
