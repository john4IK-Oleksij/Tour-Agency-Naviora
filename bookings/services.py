"""Atomic transitions for demo reservations."""

from datetime import timedelta

from django.db import transaction
from django.db.models import F
from django.utils import timezone

from bookings.models import Booking
from tours.models import Tour

PENDING_RESERVATION_DURATION = timedelta(minutes=30)
CONFIRMED_RESERVATION_DURATION = timedelta(hours=24)


def lock_booking_and_tour(booking_id: int) -> tuple[Booking, Tour | None]:
    tour_id = Booking.objects.values_list("tour_id", flat=True).get(pk=booking_id)
    tour = Tour.objects.select_for_update().get(pk=tour_id) if tour_id else None
    booking = Booking.objects.select_for_update().get(pk=booking_id)
    return booking, tour


def release_reservation(booking: Booking, tour: Tour | None, status: str) -> None:
    if booking.reservation_released_at is None:
        if tour is None:
            raise ValueError("A demo reservation must be linked to a tour.")
        Tour.objects.filter(pk=tour.pk).update(
            available_slots=F("available_slots") + booking.total_guests
        )
        booking.reservation_released_at = timezone.now()
    booking.status = status
    booking.save(update_fields=["status", "reservation_released_at", "updated_at"])


def expire_if_due(booking: Booking, tour: Tour | None) -> bool:
    if (
        booking.requires_legacy_review
        or booking.status not in {Booking.Status.PENDING, Booking.Status.DEMO_CONFIRMED}
        or booking.reservation_expires_at is None
        or booking.reservation_expires_at > timezone.now()
    ):
        return False
    status = (
        Booking.Status.EXPIRED
        if booking.status == Booking.Status.PENDING
        else Booking.Status.DEMO_COMPLETED
    )
    release_reservation(booking, tour, status)
    return True


def expire_booking(booking_id: int) -> bool:
    with transaction.atomic():
        booking, tour = lock_booking_and_tour(booking_id)
        return expire_if_due(booking, tour)
