"""Django Admin configuration for bookings."""

from django.contrib import admin

from bookings.models import Booking


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = (
        "public_id",
        "booking_type",
        "tour",
        "traveler_name",
        "total_guests",
        "total_price",
        "payment_status",
        "status",
        "created_at",
    )
    list_filter = ("status", "payment_status", "payment_method", "booking_type")
    search_fields = ("public_id", "traveler_name", "traveler_email", "tour__title")
    readonly_fields = (
        "public_id",
        "total_price",
        "unit_price_snapshot",
        "subtotal_snapshot",
        "promo_code_snapshot",
        "discount_percent_snapshot",
        "discount_amount_snapshot",
        "idempotency_key",
        "reservation_expires_at",
        "reservation_released_at",
        "requires_legacy_review",
        "created_at",
        "updated_at",
    )
