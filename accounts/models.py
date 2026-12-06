"""User and GuideProfile models with RBAC and DB-level constraints."""

import uuid
from decimal import Decimal
from typing import Any, ClassVar

from django.contrib.auth.models import AbstractUser
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils.text import slugify

from accounts.validators import phone_validator, validate_image_file


class User(AbstractUser):
    """Custom Naviora Travel user with role-based access control."""

    class Role(models.TextChoices):
        TRAVELER = "traveler", "Traveler"
        GUIDE = "guide", "Tour Guide"
        MANAGER = "manager", "Travel Manager"
        ADMIN = "admin", "Admin"

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.TRAVELER,
    )
    phone = models.CharField(
        max_length=20,
        blank=True,
        validators=[phone_validator],
    )
    avatar = models.ImageField(
        upload_to="avatars/%Y/%m/",
        blank=True,
        null=True,
        validators=[validate_image_file],
    )
    is_subscribed = models.BooleanField(default=False)
    tokens_valid_from = models.DateTimeField(null=True, blank=True)

    @property
    def is_manager_or_admin(self) -> bool:
        return self.is_superuser or self.role in {self.Role.MANAGER, self.Role.ADMIN}

    @property
    def is_guide(self) -> bool:
        return self.role == self.Role.GUIDE

    def __str__(self) -> str:
        return f"{self.username} ({self.get_role_display()})"


class GuideProfile(models.Model):
    """Public profile and moderation state for Tour Guides."""

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    slug = models.SlugField(max_length=255, unique=True, blank=True)
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="guide_profile",
    )
    bio = models.TextField(blank=True)
    languages = models.JSONField(default=list, blank=True)
    experience_years = models.PositiveSmallIntegerField(
        default=1,
        validators=[MinValueValidator(0)],
    )
    daily_rate = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("100.00"),
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    cities = models.ManyToManyField(
        "locations.City",
        related_name="guides",
        blank=True,
    )
    countries = models.ManyToManyField(
        "locations.Country",
        related_name="guides",
        blank=True,
    )
    rating = models.DecimalField(
        max_digits=3,
        decimal_places=2,
        default=Decimal("5.00"),
        validators=[MinValueValidator(Decimal("1.00")), MaxValueValidator(Decimal("5.00"))],
    )
    contact_email = models.EmailField(blank=True)
    is_suspended = models.BooleanField(default=False)
    suspension_reason = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.CheckConstraint(
                condition=Q(daily_rate__gt=Decimal("0.00")),
                name="guide_daily_rate_gt_zero",
            ),
            models.CheckConstraint(
                condition=Q(rating__gte=Decimal("1.00")) & Q(rating__lte=Decimal("5.00")),
                name="guide_rating_between_1_and_5",
            ),
        ]

    def save(self, *args: Any, **kwargs: Any) -> None:
        if not self.slug:
            base = slugify(self.user.get_full_name() or self.user.username) or "guide"
            self.slug = f"{base}-{str(self.public_id)[:8]}"
        if not self.contact_email and self.user.email:
            self.contact_email = self.user.email
        super().save(*args, **kwargs)

    @property
    def display_avatar_url(self) -> str:
        """Return uploaded user avatar or deterministic synced static avatar."""
        if self.user.avatar:
            return self.user.avatar.url
        avatar_num = ((self.pk or 1) - 1) % 24 + 1
        return f"/static/img/avatars/avatar-{avatar_num:02d}.jpg"

    def __str__(self) -> str:
        return f"Guide: {self.user.username}"


class GuideInquiry(models.Model):
    """Direct question sent by a traveler to a Tour Guide."""

    guide = models.ForeignKey(
        GuideProfile,
        on_delete=models.CASCADE,
        related_name="inquiries",
    )
    sender_name = models.CharField(max_length=120)
    sender_email = models.EmailField()
    message = models.TextField(max_length=2000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = "Guide inquiries"
        ordering: ClassVar[list[str]] = ["-created_at"]

    def __str__(self) -> str:
        return f"Inquiry from {self.sender_email} to {self.guide.user.username}"


class Notification(models.Model):
    """Service notification for a user (review prompt, trip reminder, manager notice)."""

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    title = models.CharField(max_length=160)
    body = models.TextField(max_length=1000, blank=True)
    link = models.CharField(max_length=255, blank=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering: ClassVar[list[str]] = ["-created_at"]

    def __str__(self) -> str:
        return f"Notification({self.user.username}): {self.title}"
