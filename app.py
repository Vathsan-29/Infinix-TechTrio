import logging
import os
from datetime import timedelta
from urllib.parse import urlparse

import click
from flask import Flask, jsonify, request
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.security import generate_password_hash

import config
from common.auth_utils import validate_password
from common.db import close_db, init_db, get_db
from common.time_utils import now_ist
from modules.m1_registration import bp as registration_bp
from modules.m2_login import bp as login_bp, pages as login_pages_bp
from modules.m3_personal_info import bp as personal_bp
from modules.m4_academic_info import bp as academic_bp
from modules.m5_scholarship_listing import bp as listing_bp
from modules.m6_scholarship_admin import bp as sch_admin_bp
from modules.m7_eligibility_criteria import bp as criteria_bp
from modules.m8_eligibility_verification import bp as eligibility_bp
from modules.m9_matching import bp as matching_bp
from modules.m10_recommendation import bp as recommendation_bp
from modules.m11_document_upload import bp as upload_bp
from modules.m12_document_verification import bp as verify_bp
from modules.m13_application_submission import bp as submit_bp
from modules.m14_application_tracking import bp as track_bp
from modules.m15_application_approval import bp as approval_bp
from modules.m16_admin_dashboard import bp as dashboard_bp
from modules.m17_extras import bp as extras_bp

BLUEPRINTS = (
    registration_bp, login_bp, login_pages_bp, personal_bp, academic_bp, listing_bp, sch_admin_bp,
    criteria_bp, eligibility_bp, matching_bp, recommendation_bp, upload_bp, verify_bp,
    submit_bp, track_bp, approval_bp, dashboard_bp, extras_bp,
)

STATE_CHANGING_METHODS = {"POST", "PUT", "PATCH", "DELETE"}

CSP_POLICY = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self'; "
    "img-src 'self' data: blob:; "
    "font-src 'self'; "
    "frame-src 'self'; "
    "connect-src 'self'; "
    "object-src 'none'; "
    "base-uri 'self'; "
    "frame-ancestors 'none'; "
    "form-action 'self'"
)


def _configure_logging():
    logging.basicConfig(
        level=os.environ.get("LOG_LEVEL", "INFO"),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )


def create_app(database=None, upload_folder=None, testing=False, email_backend=None):
    _configure_logging()
    app_env = config.get_app_env()
    is_prod = (app_env == "production") and not testing

    if not testing and app_env == "development" and not (os.environ.get("SECRET_KEY") or "").strip():
        logging.getLogger("fundmyfuture").warning(
            "SECRET_KEY is unset; using ephemeral development key (sessions reset on restart)."
        )

    app = Flask(__name__)
    app.config.update(
        APP_ENV=app_env,
        SECRET_KEY=config.resolve_secret_key(testing=testing),
        DATABASE=database or config.DATABASE,
        UPLOAD_FOLDER=upload_folder or config.UPLOAD_FOLDER,
        MAX_CONTENT_LENGTH=config.MAX_CONTENT_LENGTH,
        MAX_DOCUMENT_BYTES=config.MAX_DOCUMENT_BYTES,
        SESSION_COOKIE_HTTPONLY=config.SESSION_COOKIE_HTTPONLY,
        SESSION_COOKIE_SAMESITE=config.SESSION_COOKIE_SAMESITE,
        SESSION_COOKIE_SECURE=is_prod,
        PERMANENT_SESSION_LIFETIME=timedelta(hours=config.SESSION_LIFETIME_HOURS),
        EMAIL_BACKEND=email_backend or config.EMAIL_BACKEND,
        SMTP_HOST=config.SMTP_HOST,
        SMTP_PORT=config.SMTP_PORT,
        SMTP_USER=config.SMTP_USER,
        SMTP_PASSWORD=config.SMTP_PASSWORD,
        SMTP_FROM=config.SMTP_FROM,
        SMTP_USE_TLS=config.SMTP_USE_TLS,
        TESTING=testing,
    )

    if config.TRUST_PROXY:
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)

    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    app.teardown_appcontext(close_db)

    for bp in BLUEPRINTS:
        app.register_blueprint(bp)

    with app.app_context():
        init_db()

    @app.before_request
    def csrf_origin_check():
        """SEC-9: Defence-in-depth Origin/Referer validation on state-changing requests."""
        if request.method not in STATE_CHANGING_METHODS:
            return None
        origin = request.headers.get("Origin")
        if origin:
            if origin == "null" or urlparse(origin).netloc != request.host:
                return jsonify(error="Cross-origin request blocked"), 403
            return None
        referer = request.headers.get("Referer")
        if referer and urlparse(referer).netloc != request.host:
            return jsonify(error="Cross-origin request blocked"), 403
        return None

    @app.after_request
    def add_security_headers(response):
        """SEC-7: Security headers on every response."""
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        response.headers.setdefault("Content-Security-Policy", CSP_POLICY)
        if is_prod:
            response.headers.setdefault(
                "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
            )
        return response

    @app.get("/app")
    def frontend():
        return app.send_static_file("index.html")

    @app.get("/favicon.svg")
    def favicon_svg():
        return app.send_static_file("favicon.svg")

    @app.get("/logo.jpeg")
    def logo_file():
        return app.send_static_file("logo.jpeg")

    @app.get("/")
    def index():
        return jsonify(service="FundMyFuture API", status="ok")

    @app.get("/health")
    def health():
        try:
            get_db().execute("SELECT 1").fetchone()
            return jsonify(status="ok", database="ok", timestamp=now_ist())
        except Exception:
            return jsonify(status="degraded", database="error", timestamp=now_ist()), 503

    @app.errorhandler(HTTPException)
    def http_error(e):
        return jsonify(error=e.description if e.code != 413 else "Request too large"), e.code

    @app.cli.command("create-admin")
    @click.option("--name", prompt=True)
    @click.option("--email", prompt=True)
    @click.option("--password", prompt=True, hide_input=True, confirmation_prompt=True)
    def create_admin(name, email, password):
        """Create an admin account (admins cannot self-register)."""
        pw_errors = validate_password(password)
        if pw_errors:
            raise click.ClickException("Password does not meet policy: " + "; ".join(pw_errors))
        db = get_db()
        now = now_ist()
        db.execute(
            """INSERT INTO users(name,email,password_hash,role,email_verified,email_verified_at,created_at)
               VALUES (?,?,?,'admin',1,?,?)""",
            (name.strip(), email.strip().lower(), generate_password_hash(password), now, now),
        )
        db.commit()
        click.echo(f"Admin {email} created")

    return app


if __name__ == "__main__":
    # Development server ONLY — use gunicorn or waitress in production (see README).
    os.environ.setdefault("APP_ENV", "development")
    create_app().run(debug=False)
