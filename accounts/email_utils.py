"""Hardened email utilities: Header Injection prevention, validation, and retry."""

import logging
from smtplib import SMTPException

from django.core.mail import EmailMessage
from django.core.validators import validate_email

logger = logging.getLogger("naviora")


def clean_email_subject(subject: str) -> str:
    """Strip CR/LF characters to prevent Email Header Injection."""
    return " ".join(subject.replace("\r", " ").replace("\n", " ").split()).strip()


def send_with_retry(
    subject: str,
    body: str,
    recipient_list: list[str],
    max_retries: int = 3,
) -> bool:
    """Validate recipients, sanitize subject, and send email with retries."""
    safe_subject = clean_email_subject(subject)
    for recipient in recipient_list:
        validate_email(recipient)

    email = EmailMessage(subject=safe_subject, body=body, to=recipient_list)
    for attempt in range(1, max_retries + 1):
        try:
            email.send(fail_silently=False)
            logger.info("Email sent successfully: subject=%s to=%s", safe_subject, recipient_list)
            return True
        except (OSError, SMTPException) as exc:
            logger.warning(
                "Email attempt %s/%s failed: subject=%s error=%s",
                attempt,
                max_retries,
                safe_subject,
                exc,
            )
    logger.error("Email delivery failed after %s attempts: subject=%s", max_retries, safe_subject)
    return False
