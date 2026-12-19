# FundMyFuture — Scholarship Eligibility & Recommendation Platform

**FundMyFuture** is a production-style, full-stack scholarship eligibility, recommendation, and application-tracking platform built with **Python Flask, SQLite, REST APIs, and native ES-module JavaScript** (no build step).

---

## Features

### Student Portal
- Student registration with **email OTP verification** (6-digit hashed code, 10 min expiry, resend cooldown, hourly cap).
- Secure login with **rate limiting & lockout**, forgot-password OTP reset, and password policy checklist.
- **Read-only Profile** page + **Settings** page (Account, Profile editing / edit requests, Language).
- **Profile locking** after first save per section (`personal`, `academic`) with an admin-approved 48-hour unlock workflow.
- **Dynamic profile fields** configured by admins, with Indian state/UT dropdown, 10-digit mobile, and pincode validation.
- Personalized scholarship recommendations, gap analysis, search/filter/sort, bookmarks, and deadline reminders (IST).
- Interactive **What-If Eligibility Simulator** (`step="any"` on income and percentage).
- **Required documents checklist** — upload only documents required by eligible scholarships or active applications (`PDF`, `PNG`, `JPG`, up to 2 MB).
- Application submission, status timeline tracking, withdrawal, and one-time re-application.
- Top-right **notifications bell dropdown** with unread badge, Mark all read, and 60-second polling.
- English and Tamil (`ta`) language support with `<html lang>` updates.

### Admin Portal
- **Dashboard** with status breakdown, document verification pipeline, per-scholarship funding, and closing-soon alerts.
- Scholarship CRUD, eligibility criteria (with Indian state/UT validation), and required document configuration.
- **Verify Documents** with preview, auto-check diagnostics, rejection reason presets, re-open, and bulk-verify clean documents.
- **Applications** review queue, batched serialization, override-reason enforcement when approving ineligible/closed scholarships, and IST CSV export.
- **Profile Requests** queue to approve (48h unlock) or reject student profile edit requests with notes.
- **Profile Requirements** config to toggle required/optional, reorder, add custom fields, or deactivate fields (with criteria-usage guards).
- **Students** directory with profile inspection (including custom fields) and **Admins** management.
- **Activity Logs** with date-range filtering, pagination, and IST CSV export.

---

## Database Schema (19 tables)

FundMyFuture uses SQLite (`PRAGMA journal_mode=WAL`, `foreign_keys=ON`, `busy_timeout=5000`) with ordered, idempotent migrations tracked in `schema_version`:

1. `schema_version`
2. `users`
3. `personal_info`
4. `academic_info`
5. `scholarships`
6. `eligibility_criteria`
7. `scholarship_documents`
8. `documents`
9. `applications`
10. `status_history`
11. `activity_logs`
12. `notifications`
13. `password_resets`
14. `bookmarks`
15. `profile_change_requests`
16. `profile_fields`
17. `profile_field_values`
18. `email_otps`
19. `rate_limits`

All application timestamps are stored and displayed in **IST (`Asia/Kolkata`, `+05:30`)**.

---

## Environment Variables

Copy `.env.example` to `.env` (never commit `.env`):

| Variable | Default | Description |
|---|---|---|
| `APP_ENV` | `production` | Set to `development` for local runs. |
| `SECRET_KEY` | *(required in prod)* | Flask session signing key. Generate with `python -c "import secrets; print(secrets.token_hex(32))"`. |
| `DATABASE` | `scholarship.db` | Path to the SQLite database file. |
| `UPLOAD_FOLDER` | `uploads` | Directory for uploaded student documents (outside `static/`). |
| `ADMIN_EMAIL` | `admin@example.com` | Initial admin email used by `seed.py`. |
| `ADMIN_PASSWORD` | *(auto-generated)* | Initial admin password for `seed.py`. Must satisfy the password policy. If unset, a random password is generated and printed once. |
| `EMAIL_BACKEND` | `console` | `console` (prints OTP/reset codes to server stdout only) or `smtp`. |
| `SMTP_HOST` | `""` | SMTP server hostname (required when `EMAIL_BACKEND=smtp`). |
| `SMTP_PORT` | `587` | SMTP server port. |
| `SMTP_USER` | `""` | SMTP username. |
| `SMTP_PASSWORD` | `""` | SMTP password / app password. |
| `SMTP_FROM` | `SMTP_USER` | From email address. |
| `SMTP_USE_TLS` | `1` | Enable STARTTLS (`1` / `true`). |
| `TRUST_PROXY` | `0` | Set to `1` behind a trusted reverse proxy (enables `ProxyFix`). |
| `LOG_LEVEL` | `INFO` | Python logging level. |

---

## Local Setup & Run

```bash
pip install -r requirements.txt
cp .env.example .env
# Edit .env and set APP_ENV=development (and SECRET_KEY for persistent sessions)
python seed.py
python app.py
```

Open `http://127.0.0.1:5000/app`.

### Create an Admin Account via CLI

```bash
flask --app app create-admin
```

---

## Testing

```bash
# Full unit, integration, hardening, and feature tests
python -m unittest discover -s tests -v

# End-to-end smoke flow
python test_flow.py
```

Health check endpoint: `GET /health`.

---

## Production Notes

- Set `APP_ENV=production` and a strong random `SECRET_KEY`.
- **Do not** run the Flask development server (`python app.py`) in production. Use a WSGI server:
  - **Linux/macOS:** `gunicorn -w 2 -b 0.0.0.0:8000 "app:create_app()"`
  - **Windows:** `waitress-serve --host=0.0.0.0 --port=8000 --call app:create_app`
- Configure `EMAIL_BACKEND=smtp` with real SMTP credentials in environment variables.
- Run behind HTTPS so `SESSION_COOKIE_SECURE=True` and HSTS work properly. Set `TRUST_PROXY=1` when behind Nginx/Cloudflare/ALB.
- Mount `DATABASE` and `UPLOAD_FOLDER` on persistent storage (not ephemeral disk).

---

## Security Highlights

- Role re-read from DB on every request; sessions store only `user_id`.
- Password policy: 8–128 chars, upper, lower, digit, and special from `@#$%^&*!?_-`.
- No OTPs, reset codes, passwords, or tokens are ever returned in API responses or logs.
- Strict CSP (`default-src 'self'`, no `unsafe-inline`), `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: same-origin`, HSTS in production.
- Origin/Referer check on state-changing requests (`POST`, `PUT`, `PATCH`, `DELETE`).
- POST-only `/logout`.
- Uploads validated by extension, size (2 MB), and magic-byte signature; served with `nosniff` and `attachment` for non-image/PDF types.

See [CHANGELOG.md](CHANGELOG.md) for release notes and [ROADMAP.md](ROADMAP.md) for the backlog.
