"""Email delivery backend for OTP verification and password resets.

Backends (via EMAIL_BACKEND env var or app config):
  console (default) - prints the message to server stdout only (never in API responses)
  smtp              - sends HTML + plain-text email via SMTP
  memory            - stores messages in OUTBOX (used only by automated tests)
"""
import html
import logging
import os
import smtplib
from email.message import EmailMessage
from flask import current_app, has_app_context

logger = logging.getLogger("fundmyfuture.mailer")

# In-memory outbox populated ONLY when EMAIL_BACKEND == "memory" (for automated tests).
OUTBOX = []


def clear_outbox():
    OUTBOX.clear()


def _cfg(key, default=""):
    if has_app_context() and key in current_app.config:
        return current_app.config[key]
    return os.environ.get(key, default)


def _render_html(subject, heading, body_text, code=None, expires_minutes=10):
    safe_subject = html.escape(subject)
    safe_heading = html.escape(heading)
    safe_body = html.escape(body_text).replace("\n", "<br>")
    code_block = ""
    if code:
        safe_code = html.escape(code)
        code_block = f"""
        <div style="margin:24px 0;text-align:center;">
          <div style="display:inline-block;padding:14px 28px;border-radius:12px;
                      background:#EFF6FF;border:1px solid #bfdbfe;
                      font-family:monospace;font-size:28px;font-weight:700;
                      letter-spacing:6px;color:#07366B;">{safe_code}</div>
          <p style="color:#587091;font-size:13px;margin-top:8px;">
            This code expires in {int(expires_minutes)} minutes. Do not share it with anyone.
          </p>
        </div>"""
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>{safe_subject}</title></head>
<body style="margin:0;padding:24px;background:#EFF6FF;font-family:'Segoe UI',system-ui,sans-serif;color:#1b3556;">
  <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width:520px;margin:0 auto;background:#ffffff;border-radius:16px;border:1px solid #d9e6f5;overflow:hidden;">
    <tr><td style="background:#07366B;padding:20px 28px;color:#ffffff;">
      <strong style="font-size:18px;letter-spacing:-0.01em;">Fund MyFuture</strong>
      <div style="font-size:12px;color:#cbd5e1;margin-top:2px;">From Financial Hurdles to Future Builders</div>
    </td></tr>
    <tr><td style="padding:28px;">
      <h1 style="margin:0 0 12px;font-size:20px;color:#07366B;">{safe_heading}</h1>
      <p style="margin:0;line-height:1.6;font-size:15px;">{safe_body}</p>
      {code_block}
      <p style="margin:24px 0 0;font-size:12px;color:#587091;">
        If you did not request this email, you can safely ignore it.
      </p>
    </td></tr>
  </table>
</body></html>"""


def send_otp_email(to_email, purpose, code, expires_minutes=10):
    """Send a 6-digit OTP email using the configured EMAIL_BACKEND."""
    if purpose == "verify":
        subject = "Verify your Fund MyFuture email"
        heading = "Verify your email address"
        text = (
            f"Welcome to Fund MyFuture!\n\n"
            f"Enter this 6-digit verification code to activate your account:\n\n"
            f"  {code}\n\n"
            f"It expires in {expires_minutes} minutes."
        )
    else:
        subject = "Reset your Fund MyFuture password"
        heading = "Password reset code"
        text = (
            f"We received a request to reset your Fund MyFuture password.\n\n"
            f"Use this 6-digit code to set a new password:\n\n"
            f"  {code}\n\n"
            f"It expires in {expires_minutes} minutes."
        )

    html_body = _render_html(subject, heading, text.split("Enter this")[0] if purpose == "verify"
                             else "We received a request to reset your Fund MyFuture password.",
                             code=code, expires_minutes=expires_minutes)
    backend = (_cfg("EMAIL_BACKEND", "console") or "console").strip().lower()

    if backend == "memory":
        OUTBOX.append({
            "to": to_email,
            "purpose": purpose,
            "subject": subject,
            "code": code,
            "text": text,
            "html": html_body,
        })
        return True

    if backend == "smtp":
        host = _cfg("SMTP_HOST", "")
        port = int(_cfg("SMTP_PORT", 587) or 587)
        user = _cfg("SMTP_USER", "")
        password = _cfg("SMTP_PASSWORD", "")
        sender = _cfg("SMTP_FROM", user or "noreply@fundmyfuture.local")
        use_tls = str(_cfg("SMTP_USE_TLS", "1")).lower() in ("1", "true", "yes")
        if not host:
            logger.error("EMAIL_BACKEND=smtp but SMTP_HOST is not configured")
            return False
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = sender
        msg["To"] = to_email
        msg.set_content(text)
        msg.add_alternative(html_body, subtype="html")
        try:
            with smtplib.SMTP(host, port, timeout=15) as server:
                if use_tls:
                    server.starttls()
                if user and password:
                    server.login(user, password)
                server.send_message(msg)
            return True
        except Exception as exc:
            logger.error("SMTP delivery failed: %s", type(exc).__name__)
            return False

    # Default: console backend — print to server stdout ONLY (never returned in API responses).
    print(f"[FundMyFuture Email Console] To: {to_email} | Subject: {subject} | Code: {code} (valid {expires_minutes} min)", flush=True)
    return True
