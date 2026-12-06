"""Durable, bounded delivery of demo voucher emails."""

import logging
import uuid
from datetime import datetime, timedelta
from smtplib import (
    SMTPAuthenticationError,
    SMTPException,
    SMTPRecipientsRefused,
    SMTPResponseException,
    SMTPServerDisconnected,
)

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.core.mail import EmailMessage
from django.db import transaction
from django.db.models import F, Q
from django.utils import timezone
from django.utils.crypto import salted_hmac

from bookings.models import Booking, VoucherEmail, VoucherEmailRateLimit
from bookings.pdf_voucher import generate_booking_voucher_pdf

logger = logging.getLogger("naviora")
MAX_ATTEMPTS = 3
MAX_MANUAL_RETRIES = 2
RETRY_DELAY = timedelta(minutes=5)
CLAIM_TIMEOUT = timedelta(minutes=5)
RATE_WINDOW = timedelta(hours=1)
MAX_RECIPIENT_ATTEMPTS = 5


def recipient_allowed(email: str) -> bool:
    return settings.DEMO_VOUCHER_EMAIL_ENABLED and email.casefold() in {
        address.casefold() for address in settings.DEMO_VOUCHER_EMAIL_ALLOWLIST
    }


def reserve_recipient_attempt(email: str) -> datetime | None:
    now = timezone.now()
    recipient_hash = salted_hmac(
        "bookings.voucher_email.rate", email.casefold(), algorithm="sha256"
    ).hexdigest()
    with transaction.atomic():
        rate, _ = VoucherEmailRateLimit.objects.get_or_create(
            recipient_hash=recipient_hash, defaults={"window_started_at": now}
        )
        rate = VoucherEmailRateLimit.objects.select_for_update().get(pk=rate.pk)
        if rate.window_started_at + RATE_WINDOW <= now:
            rate.window_started_at = now
            rate.attempts = 0
        if rate.attempts >= MAX_RECIPIENT_ATTEMPTS:
            return rate.window_started_at + RATE_WINDOW
        rate.attempts += 1
        rate.save(update_fields=["window_started_at", "attempts"])
    return None


def process_voucher_email(job_id: int) -> bool:
    now = timezone.now()
    claimable = Q(status=VoucherEmail.Status.PENDING, next_attempt_at__lte=now) | Q(
        status=VoucherEmail.Status.SENDING, claimed_at__lte=now - CLAIM_TIMEOUT
    )
    token = uuid.uuid4()
    jobs = VoucherEmail.objects.filter(pk=job_id).filter(claimable)
    if jobs.filter(attempts__gte=MAX_ATTEMPTS).update(
        status=VoucherEmail.Status.FAILED, last_error="attempts_exhausted",
        claim_token=None, claimed_at=None, updated_at=now,
    ):
        return True
    claimed = jobs.filter(attempts__lt=MAX_ATTEMPTS).update(
        status=VoucherEmail.Status.SENDING, claim_token=token, claimed_at=now,
        attempts=F("attempts") + 1, updated_at=now,
    )
    if not claimed:
        return False
    job = VoucherEmail.objects.select_related("booking__tour", "booking__guide__user").get(
        pk=job_id, claim_token=token
    )
    booking = job.booking
    error = ""
    transient = False
    if not recipient_allowed(booking.traveler_email):
        error = "delivery_disabled_or_recipient_not_allowed"
    elif settings.EMAIL_BACKEND in {
        "django.core.mail.backends.console.EmailBackend",
        "django.core.mail.backends.dummy.EmailBackend",
    }:
        error = "non_delivery_email_backend"
    elif booking.requires_legacy_review or booking.status not in {
        Booking.Status.DEMO_CONFIRMED, Booking.Status.DEMO_COMPLETED
    }:
        error = "reservation_not_confirmed"
    else:
        retry_at = reserve_recipient_attempt(booking.traveler_email)
        if retry_at is not None:
            VoucherEmail.objects.filter(pk=job_id, claim_token=token).update(
                status=VoucherEmail.Status.PENDING, next_attempt_at=retry_at,
                attempts=F("attempts") - 1, claim_token=None, claimed_at=None,
                last_error="recipient_rate_limited", updated_at=timezone.now(),
            )
            return True
        try:
            email = EmailMessage(
                subject="[Naviora DEMO] Simulated reservation - not valid for travel",
                body=(
                    "This is a fictional demo trip. No payment has been taken.\n"
                    "The attached demo voucher is not valid for travel.\n"
                    f"Reference: {booking.public_id}\n"
                    f"Travelers: {booking.total_guests}\n"
                    f"Price per traveler: ${booking.unit_price_snapshot}\n"
                    f"Subtotal: ${booking.subtotal_snapshot}\n"
                    f"Promo code: {booking.promo_code_snapshot or 'None'}\n"
                    f"Discount: {booking.discount_percent_snapshot}% "
                    f"(${booking.discount_amount_snapshot})\n"
                    f"Demo total: ${booking.total_price}\n"
                ),
                to=[booking.traveler_email],
            )
            email.attach(
                "demo-voucher.pdf", generate_booking_voucher_pdf(booking), "application/pdf"
            )
            if email.send(fail_silently=False) != 1:
                error = "provider_did_not_accept"
        except SMTPAuthenticationError:
            error = "smtp_authentication"
        except SMTPRecipientsRefused as exc:
            error = "smtp_recipient_refused"
            transient = bool(exc.recipients) and all(
                400 <= response[0] < 500 for response in exc.recipients.values()
            )
        except SMTPResponseException as exc:
            error = "smtp_response"
            transient = 400 <= exc.smtp_code < 500
        except (OSError, SMTPServerDisconnected) as exc:
            error = type(exc).__name__[:64]
            transient = True
        except (SMTPException, ValueError, ImproperlyConfigured) as exc:
            error = type(exc).__name__[:64]
    now = timezone.now()
    if error:
        retry = transient and job.attempts < MAX_ATTEMPTS
        VoucherEmail.objects.filter(pk=job_id, claim_token=token).update(
            status=VoucherEmail.Status.PENDING if retry else VoucherEmail.Status.FAILED,
            next_attempt_at=now + RETRY_DELAY, last_error=error,
            claim_token=None, claimed_at=None, updated_at=now,
        )
        logger.warning("Voucher email job %s failed: %s", job_id, error)
    else:
        VoucherEmail.objects.filter(pk=job_id, claim_token=token).update(
            status=VoucherEmail.Status.ACCEPTED, last_error="", claim_token=None,
            claimed_at=None, updated_at=now,
        )
    return True
