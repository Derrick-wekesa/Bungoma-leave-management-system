from __future__ import annotations

from typing import Iterable

from app.services.email_service import EmailService


def notify_leave_submitted(to_emails: Iterable[str], employee_name: str, ref_code: str) -> None:
    subject = f"New Leave Request · {employee_name} · {ref_code}"
    text = f"A new leave request has been submitted by {employee_name}. Reference: {ref_code}."
    EmailService.send(subject, to_emails, body_text=text)


def notify_leave_decision(to_emails: Iterable[str], employee_name: str, ref_code: str, decision: str, comments: str | None = None) -> None:
    subject = f"Leave {decision} · {employee_name} · {ref_code}"
    text = f"The leave request {ref_code} for {employee_name} was {decision}."
    if comments:
        text += f" Comments: {comments}"
    EmailService.send(subject, to_emails, body_text=text)


