from __future__ import annotations

import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Iterable, Optional

from flask import current_app


class EmailService:
    """Minimal SMTP email sender with HTML/text support.

    Reads configuration from Flask app config:
      - MAIL_SERVER (str)
      - MAIL_PORT (int)
      - MAIL_USE_TLS (bool)
      - MAIL_USE_SSL (bool)
      - MAIL_USERNAME (str)
      - MAIL_PASSWORD (str)
      - MAIL_DEFAULT_SENDER (str/email)
    """

    @staticmethod
    def _connect():
        host = current_app.config.get("MAIL_SERVER", "localhost")
        port = int(current_app.config.get("MAIL_PORT", 25))
        use_tls = bool(current_app.config.get("MAIL_USE_TLS", False))
        use_ssl = bool(current_app.config.get("MAIL_USE_SSL", False))

        if use_ssl:
            server = smtplib.SMTP_SSL(host, port, timeout=10)
        else:
            server = smtplib.SMTP(host, port, timeout=10)
        server.ehlo()
        if use_tls and not use_ssl:
            server.starttls()
            server.ehlo()

        username = current_app.config.get("MAIL_USERNAME")
        password = current_app.config.get("MAIL_PASSWORD")
        if username and password:
            server.login(username, password)
        return server

    @staticmethod
    def send(subject: str, recipients: Iterable[str], body_text: str = "", body_html: Optional[str] = None, sender: Optional[str] = None) -> None:
        recipients = list(recipients)
        if not recipients:
            return

        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = sender or current_app.config.get("MAIL_DEFAULT_SENDER", "no-reply@example.com")
        msg["To"] = ", ".join(recipients)

        if body_text:
            msg.attach(MIMEText(body_text, "plain"))
        if body_html:
            msg.attach(MIMEText(body_html, "html"))

        server = EmailService._connect()
        try:
            server.sendmail(msg["From"], recipients, msg.as_string())
        finally:
            try:
                server.quit()
            except Exception:
                pass


