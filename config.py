import os
import secrets

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

# Load .env automatically if python-dotenv is installed (optional dependency).
try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(BASE_DIR, ".env"))
except ImportError:
    pass


def get_app_env() -> str:
    return (os.environ.get("APP_ENV") or "production").strip().lower()


def resolve_secret_key(testing: bool = False) -> str:
    key = (os.environ.get("SECRET_KEY") or "").strip()
    if key:
        return key
    if testing or get_app_env() == "development":
        return secrets.token_hex(32)
    raise RuntimeError(
        "SECRET_KEY environment variable must be set when APP_ENV is not 'development'."
    )


DATABASE = os.environ.get("DATABASE", os.path.join(BASE_DIR, "scholarship.db"))
UPLOAD_FOLDER = os.environ.get("UPLOAD_FOLDER", os.path.join(BASE_DIR, "uploads"))

# Hard cap on a whole request (Flask rejects bigger ones with HTTP 413)
MAX_CONTENT_LENGTH = 5 * 1024 * 1024
# Cap on a single uploaded document
MAX_DOCUMENT_BYTES = 2 * 1024 * 1024

# Session cookie hardening
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_LIFETIME_HOURS = 8

# Email delivery: "console" (default) | "smtp" | "memory"
EMAIL_BACKEND = (os.environ.get("EMAIL_BACKEND") or "console").strip().lower()
SMTP_HOST = os.environ.get("SMTP_HOST", "")
SMTP_PORT = int(os.environ.get("SMTP_PORT", "587") or 587)
SMTP_USER = os.environ.get("SMTP_USER", "")
SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "")
SMTP_FROM = os.environ.get("SMTP_FROM", "")
SMTP_USE_TLS = os.environ.get("SMTP_USE_TLS", "1")

# ProxyFix opt-in for deployments behind Nginx/Cloudflare/ALB
TRUST_PROXY = os.environ.get("TRUST_PROXY", "0") == "1"

# Static asset cache-busting version
ASSET_VERSION = os.environ.get("ASSET_VERSION", "20261219")
