"""Models for the Custom Tour Builder (CustomTourRequest)."""

import uuid
from decimal import Decimal
from typing import ClassVar

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import F, Q

from accounts.models import GuideProfile
from locations.models import City
from tours.models import Tour


class CustomTourRequest(models.Model):
    """Traveler-built custom trip request with server-calculated pricing."""

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        SUBMITTED = "submitted", "Submitted"
        UNDER_REVIEW = "under_review", "Under Review"
        APPROVED = "approved", "Approved"
        BOOKED = "booked", "Booked"
        REJECTED = "rejected", "Rejected"

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="custom_tour_requests",
    )
    destination_city = models.ForeignKey(
        City,
        on_delete=models.PROTECT,
        related_name="custom_tour_requests",
    )
    start_date = models.DateField()
    end_date = models.DateField()
    adults = models.PositiveSmallIntegerField(
        default=1,
        validators=[MinValueValidator(1)],
    )
    children = models.PositiveSmallIntegerField(default=0)
    infants = models.PositiveSmallIntegerField(default=0)
    transport = models.CharField(
        max_length=20,
        choices=Tour.TransportType.choices,
        default=Tour.TransportType.PLANE,
    )
    selected_activities = models.JSONField(default=list, blank=True)
    selected_amenities = models.JSONField(default=list, blank=True)
    preferred_guide = models.ForeignKey(
        GuideProfile,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="custom_tour_requests",
    )
    estimated_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    final_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.SUBMITTED,
    )
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering: ClassVar[list[str]] = ["-created_at"]
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.CheckConstraint(
                condition=Q(end_date__gt=F("start_date")),
                name="custom_tour_end_after_start",
            ),
            models.CheckConstraint(
                condition=Q(adults__gte=1),
                name="custom_tour_adults_gte_one",
            ),
            models.CheckConstraint(
                condition=Q(estimated_price__gt=Decimal("0.00")),
                name="custom_tour_estimated_price_gt_zero",
            ),
        ]

    @property
    def nights(self) -> int:
        return max(1, (self.end_date - self.start_date).days)

    def __str__(self) -> str:
        return f"Custom Tour -> {self.destination_city.name} ({self.public_id})"
