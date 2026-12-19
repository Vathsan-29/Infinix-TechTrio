# Changelog

All notable changes to **FundMyFuture** are documented in this file.

## [2.0.0] — 2026-12-19

### Fixed (Phase 1 — Blocker Bugs)
- Removed `onclick="event.stopPropagation()"` from modals so all modal buttons (Close, Verify, Reject, Re-open, Start review, Approve, Withdraw, Mark all read) work properly; added Esc close, `role="dialog"`, `aria-modal="true"`, focus trap, and focus restoration.
- Surfaced document `auto_check_problems` inside the admin application review sheet with clear re-upload guidance.
- Fixed toast verb typo (`"Document verifyed"` → `"Document verified"`).
- Standardized all backend timestamps, CSV exports, and frontend displays to **IST (`Asia/Kolkata`, `+05:30`)** with one-time migration of existing UTC timestamps.
- Fixed What-If family income input (`step="any"` instead of `step="10000"`).
- Prevented unnecessary scroll-to-top and state loss on in-page filtering/actions.
- Formatted date-only deadlines safely without timezone day-shift; computed `days_left` server-side in IST.
- Allowed read-only access to inactive/expired scholarships when a student has an application on file.
- Converted profile `PUT` endpoints to partial updates with validation for 10-digit Indian mobile numbers, 6-digit pincodes, and a validated Indian states/UT dropdown.
- Added approval warning checks and mandatory `override_reason` when approving an ineligible student or closed/inactive scholarship.
- Validated input types in `m6_scholarship_admin` to return `400` instead of `500`.
- Handled concurrent document upload `IntegrityError` with `409` and file cleanup.
- Removed duplicate `notification_created` audit log rows in `notify_user`.
- Batched N+1 queries in approval queue serialization and admin students listing.
- Made `/logout` POST-only.
- Removed dangling `@font-face` references, added SVG favicon, fixed docstrings and `og:image`.

### Security (Phase 2 — Hardening)
- Removed `demo_reset_code` and `LOCAL_DEMO_RESET` completely; OTPs and reset codes are delivered solely via `common/mailer.py` (`console` / `smtp`).
- Required `SECRET_KEY` outside `APP_ENV=development`.
- Removed hardcoded admin credentials from `seed.py` and README; reads `ADMIN_EMAIL`/`ADMIN_PASSWORD` from env or generates a random strong password printed once.
- Added DB-backed rate limiting and 15-minute lockout (5 failures per email+IP) on login, OTP verify/resend, and password reset.
- Added audit logging for admin document views, student detail views, profile changes, profile change decisions, OTP events (without codes), and config changes; added date-range filtering and pagination to logs.
- Unified forgot-password and resend-OTP responses to prevent account enumeration.
- Added strict security headers (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: same-origin`, strict CSP without `unsafe-inline`, and HSTS in production).
- Enabled `SESSION_COOKIE_SECURE=True` in production and opt-in `ProxyFix` via `TRUST_PROXY=1`.
- Added Origin/Referer CSRF check on state-changing requests.
- Served uploads with `nosniff` and `Content-Disposition: attachment` for non-image/PDF files.
- Enabled SQLite WAL mode and `busy_timeout`, and added `/health` endpoint.

### Added / Changed (Phases 3–9)
- **Dashboard cleanup (R1–R4):** Renamed "Admin dashboard" to "Dashboard"; removed Students, Activity Logs, Open all documents buttons, and Audit log entries tile/count.
- **Notifications dropdown (R8):** Moved student notifications to top-right bell dropdown with unread badge, Mark all read, outside-click/Esc close, and 60s polling.
- **Password policy (R6):** Shared `validate_password()` enforced across register, change password, reset, admin create, CLI `create-admin`, and `seed.py`, with live frontend checklist and show/hide toggle.
- **Settings, profile lock & change requests (R10):** Profile page is read-only; Settings page hosts Account, Profile edit/request edit, and Language. Sections lock after first save (`403 profile_locked`) and unlock for 48h upon admin approval in "Profile Requests".
- **Required documents checklist (R9):** `GET /api/documents/requirements` and server-side `403 doc_type_not_required` enforcement; replaced dropdown with checklist cards; added admin rejection reason presets and bulk-verify.
- **Admin-defined profile requirements (R5):** `profile_fields` and `profile_field_values` tables, dynamic student forms and completeness, admin "Profile Requirements" page with criteria guards.
- **Email OTP verification (R7):** `email_otps` table, 6-digit hashed OTPs (10 min TTL, 5 attempts, 60s cooldown, 5/hr cap), unverified login blocked (`403 email_not_verified`), 6-box OTP UI with paste and countdown.
- **Modular ES frontend (R11):** Split `app.js` into native ES modules under `static/js/` with zero inline styles/handlers, fixed top bar, SVG icons, in-app confirm dialog, pagination, skeletons, and expanded Tamil i18n.
