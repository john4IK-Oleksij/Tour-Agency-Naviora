"""Process queued voucher emails outside the request transaction."""

from typing import Any

from django.core.management.base import BaseCommand
from django.db.models import Q
from django.utils import timezone

from bookings.models import VoucherEmail
from bookings.voucher_email import CLAIM_TIMEOUT, process_voucher_email


class Command(BaseCommand):
    help = "Process due demo voucher emails."

    def handle(self, *args: Any, **options: Any) -> None:
        now = timezone.now()
        ids = VoucherEmail.objects.filter(
            Q(status=VoucherEmail.Status.PENDING, next_attempt_at__lte=now)
            | Q(status=VoucherEmail.Status.SENDING, claimed_at__lte=now - CLAIM_TIMEOUT)
        ).order_by("pk").values_list("pk", flat=True)[:100]
        count = sum(process_voucher_email(job_id) for job_id in ids)
        self.stdout.write(f"Processed {count} demo voucher email job(s).")
