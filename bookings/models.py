"""Booking model for ready-made and custom tours with DB constraints."""

import uuid
from decimal import Decimal
from typing import ClassVar

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower, Trim

from accounts.models import GuideProfile
from accounts.validators import phone_validator
from custom_tours.models import CustomTourRequest
from tours.models import Tour


class Booking(models.Model):
    """Confirmed or pending booking with atomic server-side pricing."""

    class BookingType(models.TextChoices):
        READY_TOUR = "ready_tour", "Ready-Made Tour"
        CUSTOM_TOUR = "custom_tour", "Custom Tour"

    class PaymentMethod(models.TextChoices):
        CARD = "card", "Credit / Debit Card"
        PAYPAL = "paypal", "PayPal"
        BANK_TRANSFER = "bank_transfer", "Bank Transfer"
        OFFICE_CASH = "office_cash", "Pay at Office"

    class PaymentStatus(models.TextChoices):
        UNPAID = "unpaid", "Unpaid"
        PAID = "paid", "Paid"
        REFUNDED = "refunded", "Refunded"
        SIMULATED = "simulated", "Simulated"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        CONFIRMED = "confirmed", "Confirmed"
        IN_PROGRESS = "in_progress", "In Progress"
        COMPLETED = "completed", "Completed"
        CANCELED = "canceled", "Canceled"
        DEMO_CONFIRMED = "demo_confirmed", "Demo Confirmed"
        DEMO_COMPLETED = "demo_completed", "Demo Completed"
        EXPIRED = "expired", "Expired"

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="bookings",
    )
    booking_type = models.CharField(
        max_length=20,
        choices=BookingType.choices,
        default=BookingType.READY_TOUR,
    )
    tour = models.ForeignKey(
        Tour,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="bookings",
    )
    custom_tour = models.OneToOneField(
        CustomTourRequest,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="booking",
    )
    guide = models.ForeignKey(
        GuideProfile,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="bookings",
    )
    start_date = models.DateField()
    adults = models.PositiveSmallIntegerField(default=1, validators=[MinValueValidator(1)])
    children = models.PositiveSmallIntegerField(default=0)
    infants = models.PositiveSmallIntegerField(default=0)
    total_guests = models.PositiveSmallIntegerField(
        default=1, validators=[MinValueValidator(1)]
    )
    traveler_name = models.CharField(max_length=150)
    traveler_email = models.EmailField()
    traveler_phone = models.CharField(
        max_length=20, blank=True, validators=[phone_validator]
    )
    payment_method = models.CharField(
        max_length=20,
        choices=PaymentMethod.choices,
        default=PaymentMethod.CARD,
    )
    payment_status = models.CharField(
        max_length=20,
        choices=PaymentStatus.choices,
        default=PaymentStatus.UNPAID,
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )
    total_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    unit_price_snapshot = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True
    )
    subtotal_snapshot = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True
    )
    promo_code_snapshot = models.CharField(max_length=32, null=True, blank=True)
    discount_percent_snapshot = models.PositiveSmallIntegerField(null=True, blank=True)
    discount_amount_snapshot = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True
    )
    idempotency_key = models.UUIDField(unique=True, null=True, blank=True)
    reservation_expires_at = models.DateTimeField(null=True, blank=True)
    reservation_released_at = models.DateTimeField(null=True, blank=True)
    requires_legacy_review = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering: ClassVar[list[str]] = ["-created_at"]
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.CheckConstraint(
                condition=Q(total_price__gt=Decimal("0.00")),
                name="booking_total_price_gt_zero",
            ),
            models.CheckConstraint(
                condition=Q(total_guests__gte=1),
                name="booking_total_guests_gte_one",
            ),
        ]

    def __str__(self) -> str:
        return f"Booking {self.public_id} ({self.get_status_display()})"


class BookingMessage(models.Model):
    """Chat message between traveler and tour guide/support for a booking."""

    booking = models.ForeignKey(
        Booking,
        on_delete=models.CASCADE,
        related_name="messages",
    )
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="booking_messages",
    )
    body = models.TextField(max_length=2000)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering: ClassVar[list[str]] = ["created_at"]

    def __str__(self) -> str:
        return f"Message by {self.sender} on {self.booking.public_id}"


class VoucherEmail(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        SENDING = "sending", "Sending"
        ACCEPTED = "accepted", "Accepted for delivery"
        FAILED = "failed", "Failed"

    booking = models.OneToOneField(Booking, on_delete=models.CASCADE, related_name="voucher_email")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    attempts = models.PositiveSmallIntegerField(default=0)
    manual_retries = models.PositiveSmallIntegerField(default=0)
    next_attempt_at = models.DateTimeField()
    claimed_at = models.DateTimeField(null=True, blank=True)
    claim_token = models.UUIDField(null=True, blank=True)
    last_error = models.CharField(max_length=64, blank=True)
    updated_at = models.DateTimeField(auto_now=True)


class VoucherEmailRateLimit(models.Model):
    recipient_hash = models.CharField(max_length=64, unique=True)
    window_started_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)


class PromoCode(models.Model):
    """Discount promo code validated server-side during booking."""

    code = models.CharField(max_length=32, unique=True)
    discount_percent = models.PositiveSmallIntegerField(
        default=10, validators=[MinValueValidator(1), MaxValueValidator(99)]
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering: ClassVar[list[str]] = ["code"]
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.CheckConstraint(
                condition=Q(discount_percent__gte=1) & Q(discount_percent__lte=99),
                name="promo_discount_percent_1_to_99",
            ),
            models.CheckConstraint(
                condition=Q(code=Trim("code")) & ~Q(code=""),
                name="promo_code_nonempty_trimmed",
            ),
            models.UniqueConstraint(
                Lower(Trim("code")),
                name="promo_code_normalized_unique",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.code} (-{self.discount_percent}%)"
