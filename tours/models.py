"""Tour catalog, route cities, gallery, reviews, and wishlist models."""

import uuid
from decimal import Decimal
from typing import Any, ClassVar

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils.text import slugify

from accounts.models import GuideProfile
from accounts.validators import validate_image_file
from locations.models import City, Country


class Tour(models.Model):
    """Ready-made tour package with route, guides, slots, and pricing."""

    class TourType(models.TextChoices):
        CULTURAL = "cultural", "Cultural"
        ADVENTURE = "adventure", "Adventure"
        RELAX = "relax", "Relax"
        GASTRO = "gastro", "Gastro"
        FAMILY = "family", "Family"
        CITY_BREAK = "city_break", "City Break"

    class TransportType(models.TextChoices):
        PLANE = "plane", "Plane"
        TRAIN = "train", "Train"
        BUS = "bus", "Bus"
        CAR = "car", "Car"
        SHIP = "ship", "Ship"

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    slug = models.SlugField(max_length=255, unique=True, blank=True)
    title = models.CharField(max_length=200)
    description = models.TextField()
    country = models.ForeignKey(
        Country,
        on_delete=models.PROTECT,
        related_name="tours",
    )
    cities = models.ManyToManyField(
        City,
        through="TourCity",
        related_name="tours",
        blank=True,
    )
    guides = models.ManyToManyField(
        GuideProfile,
        related_name="tours",
        blank=True,
    )
    price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    duration_days = models.PositiveSmallIntegerField(
        default=1,
        validators=[MinValueValidator(1)],
    )
    old_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
    )
    duration_nights = models.PositiveSmallIntegerField(default=0)
    max_guests = models.PositiveSmallIntegerField(
        default=10,
        validators=[MinValueValidator(1)],
    )
    available_slots = models.PositiveSmallIntegerField(default=10)
    tour_type = models.CharField(
        max_length=20,
        choices=TourType.choices,
        default=TourType.CULTURAL,
    )
    transport = models.CharField(
        max_length=20,
        choices=TransportType.choices,
        default=TransportType.PLANE,
    )
    includes = models.JSONField(default=list, blank=True)
    excludes = models.JSONField(default=list, blank=True)
    amenities = models.JSONField(default=list, blank=True)
    itinerary = models.JSONField(default=list, blank=True)
    rating = models.DecimalField(
        max_digits=3,
        decimal_places=2,
        default=Decimal("4.80"),
        validators=[
            MinValueValidator(Decimal("1.00")),
            MaxValueValidator(Decimal("5.00")),
        ],
    )
    main_image = models.ImageField(
        upload_to="tours/%Y/%m/",
        blank=True,
        null=True,
        validators=[validate_image_file],
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering: ClassVar[list[str]] = ["-created_at"]
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.CheckConstraint(
                condition=Q(price__gt=Decimal("0.00")),
                name="tour_price_gt_zero",
            ),
            models.CheckConstraint(
                condition=Q(max_guests__gte=1),
                name="tour_max_guests_gte_one",
            ),
            models.CheckConstraint(
                condition=Q(available_slots__gte=0),
                name="tour_available_slots_gte_zero",
            ),
            models.CheckConstraint(
                condition=Q(rating__gte=Decimal("1.00"))
                & Q(rating__lte=Decimal("5.00")),
                name="tour_rating_between_1_and_5",
            ),
        ]

    def save(self, *args: Any, **kwargs: Any) -> None:
        if not self.slug:
            base = slugify(self.title) or "tour"
            self.slug = f"{base}-{str(self.public_id)[:8]}"
        super().save(*args, **kwargs)

    @property
    def display_image_url(self) -> str:
        """Return uploaded main_image URL or matching synced static city photo."""
        if self.main_image:
            return self.main_image.url
        first_stop = self.route_stops.select_related("city").first()
        if first_stop is not None:
            return f"/static/img/cities/{first_stop.city.slug}.jpg"
        return "/static/assets/img/hero-bg.jpg"

    def __str__(self) -> str:
        return self.title


class TourCity(models.Model):
    """Ordered city stop in a tour route."""

    tour = models.ForeignKey(Tour, on_delete=models.CASCADE, related_name="route_stops")
    city = models.ForeignKey(City, on_delete=models.PROTECT, related_name="tour_stops")
    order = models.PositiveSmallIntegerField(default=1)

    class Meta:
        ordering: ClassVar[list[str]] = ["order"]
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.UniqueConstraint(
                fields=["tour", "city"],
                name="unique_tour_city_stop",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.tour.title} — #{self.order} {self.city.name}"


class TourImage(models.Model):
    """Gallery image belonging to a tour."""

    tour = models.ForeignKey(Tour, on_delete=models.CASCADE, related_name="gallery")
    image = models.ImageField(
        upload_to="tours/gallery/%Y/%m/",
        validators=[validate_image_file],
    )
    caption = models.CharField(max_length=200, blank=True)
    order = models.PositiveSmallIntegerField(default=1)

    class Meta:
        ordering: ClassVar[list[str]] = ["order"]

    def __str__(self) -> str:
        return f"Image #{self.order} for {self.tour.title}"


class TourReview(models.Model):
    """Traveler review for a tour."""

    tour = models.ForeignKey(Tour, on_delete=models.CASCADE, related_name="reviews")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="tour_reviews",
    )
    rating = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    comment = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering: ClassVar[list[str]] = ["-created_at"]
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.UniqueConstraint(
                fields=["tour", "user"],
                name="unique_tour_review_per_user",
            ),
            models.CheckConstraint(
                condition=Q(rating__gte=1) & Q(rating__lte=5),
                name="tour_review_rating_1_to_5",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.user} -> {self.tour} ({self.rating}/5)"


class WishlistItem(models.Model):
    """Saved favorite tour for a traveler."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="wishlist_items",
    )
    tour = models.ForeignKey(
        Tour,
        on_delete=models.CASCADE,
        related_name="wishlisted_by",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering: ClassVar[list[str]] = ["-created_at"]
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.UniqueConstraint(
                fields=["user", "tour"],
                name="unique_wishlist_user_tour",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.user} ♥ {self.tour}"
