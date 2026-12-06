"""Release expired demo reservations."""

from typing import Any

from django.core.management.base import BaseCommand
from django.utils import timezone

from bookings.models import Booking
from bookings.services import expire_booking


class Command(BaseCommand):
    help = "Release expired demo reservations."

    def handle(self, *args: Any, **options: Any) -> None:
        ids = Booking.objects.filter(
            requires_legacy_review=False,
            status__in=[Booking.Status.PENDING, Booking.Status.DEMO_CONFIRMED],
            reservation_expires_at__lte=timezone.now(),
        ).values_list("pk", flat=True)
        count = sum(expire_booking(booking_id) for booking_id in ids.iterator())
        self.stdout.write(f"Released {count} expired demo reservation(s).")
