import os
from threading import Thread
from email.message import EmailMessage
import smtplib
from flask import current_app

try:
    from flask_mail import Mail, Message  # type: ignore
except Exception:  # pragma: no cover
    Mail = None  # type: ignore
    Message = None  # type: ignore


def _bool(x):
    if isinstance(x, bool):
        return x
    return str(x or "").strip().lower() in {"1", "true", "yes", "on"}


def _date_str(d):
    try:
        return d.strftime("%Y-%m-%d") if d else None
    except Exception:
        return str(d) if d is not None else None


def _send_via_flask_mail(app, subject, recipients, body, html=None, cc=None):
    mail = None
    if Mail is None:
        return False
    try:
        # Reuse existing extension if present
        mail = app.extensions.get("mail") if hasattr(app, "extensions") else None
    except Exception:
        mail = None
    if not mail:
        mail = Mail(app)
    msg = Message(subject=subject, recipients=list(recipients), cc=(list(cc) if cc else None))
    msg.body = body
    if html:
        msg.html = html

    def _runner():
        with app.app_context():
            mail.send(msg)

    Thread(target=_runner, daemon=True).start()
    return True


def _send_via_smtp(app, subject, recipients, body, html=None, cc=None):
    server = app.config.get("MAIL_SERVER", os.getenv("MAIL_SERVER", "localhost"))
    port = int(app.config.get("MAIL_PORT", os.getenv("MAIL_PORT", "25")))
    use_tls = _bool(app.config.get("MAIL_USE_TLS", os.getenv("MAIL_USE_TLS", False)))
    use_ssl = _bool(app.config.get("MAIL_USE_SSL", os.getenv("MAIL_USE_SSL", False)))
    username = app.config.get("MAIL_USERNAME", os.getenv("MAIL_USERNAME"))
    password = app.config.get("MAIL_PASSWORD", os.getenv("MAIL_PASSWORD"))
    default_sender = app.config.get("MAIL_DEFAULT_SENDER", os.getenv("MAIL_DEFAULT_SENDER", username or "noreply@example.com"))

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = default_sender
    msg["To"] = ", ".join(recipients)
    if cc:
        msg["Cc"] = ", ".join(cc)
    msg.set_content(body)
    if html:
        msg.add_alternative(html, subtype="html")

    def _runner():
        if use_ssl:
            smtp = smtplib.SMTP_SSL(server, port)
        else:
            smtp = smtplib.SMTP(server, port)
        try:
            smtp.ehlo()
            if use_tls and not use_ssl:
                smtp.starttls()
            if username and password:
                smtp.login(username, password)
            smtp.send_message(msg)
        finally:
            try:
                smtp.quit()
            except Exception:
                pass

    Thread(target=_runner, daemon=True).start()
    return True


def send_leave_notification(to_email, subject, body, html=None, cc=None):
    app = current_app._get_current_object()
    recipients = [to_email] if isinstance(to_email, str) else list(to_email or [])
    if not recipients:
        return False
    if Mail is not None:
        ok = _send_via_flask_mail(app, subject, recipients, body, html=html, cc=cc)
        if ok:
            return True
    return _send_via_smtp(app, subject, recipients, body, html=html, cc=cc)


def build_leave_update_email(employee_name, leave_type, start_date, end_date, update_text, reason=None):
    emp = employee_name or "Employee"
    lt = leave_type or "Leave"
    s = _date_str(start_date) or "—"
    e = _date_str(end_date) or "—"
    subject = f"Leave Request Update – {lt}"
    reason_line = f"\nReason: {reason}" if reason else ""
    body = (
        f"Hello {emp},\n\n"
        f"Your leave request ({lt}, {s} to {e}) has been updated.\n"
        f"Status: {update_text}.{reason_line}\n\n"
        f"You can view the status of your request in your portal.\n"
        f"Regards,\n"
        f"Bungoma Leave Management System"
    )
    html_reason = f"<p><strong>Reason:</strong> {reason}</p>" if reason else ""
    html = (
        f"<div style='font-family:Inter,Arial,sans-serif;line-height:1.5;color:#111827'>"
        f"<p>Hello {emp},</p>"
        f"<p>Your leave request (<strong>{lt}</strong>, {s} to {e}) has been updated.</p>"
        f"<p><strong>Status:</strong> {update_text}.</p>"
        f"{html_reason}"
        f"<p>You can view the status of your request in your portal.</p>"
        f"<p>Regards,<br/>Bungoma Leave Management System</p>"
        f"</div>"
    )
    return subject, body, html
