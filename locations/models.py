"""Geographical directory models: Continent, Country, and City."""

from decimal import Decimal
from typing import Any, ClassVar

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils.text import slugify

from accounts.validators import validate_image_file


class Continent(models.Model):
    """Top-level geographical continent."""

    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True, blank=True)
    description = models.TextField(blank=True)

    class Meta:
        ordering: ClassVar[list[str]] = ["name"]

    def save(self, *args: Any, **kwargs: Any) -> None:
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return self.name


class Country(models.Model):
    """Country belonging to a continent."""

    continent = models.ForeignKey(
        Continent,
        on_delete=models.PROTECT,
        related_name="countries",
    )
    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=140, unique=True, blank=True)
    code = models.CharField(max_length=10, blank=True)
    description = models.TextField(blank=True)

    class Meta:
        verbose_name_plural = "Countries"
        ordering: ClassVar[list[str]] = ["name"]

    def save(self, *args: Any, **kwargs: Any) -> None:
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return self.name


class City(models.Model):
    """Destination city with base nightly pricing and metadata for the Tour Builder."""

    country = models.ForeignKey(
        Country,
        on_delete=models.PROTECT,
        related_name="cities",
    )
    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=160, unique=True, blank=True)
    description = models.TextField(blank=True)
    price_per_night = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("100.00"),
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    rating = models.DecimalField(
        max_digits=3,
        decimal_places=2,
        default=Decimal("4.50"),
        validators=[
            MinValueValidator(Decimal("1.00")),
            MaxValueValidator(Decimal("5.00")),
        ],
    )
    transport_options = models.JSONField(default=list, blank=True)
    activities = models.JSONField(default=list, blank=True)
    amenities = models.JSONField(default=list, blank=True)
    latitude = models.DecimalField(
        max_digits=9, decimal_places=6, null=True, blank=True
    )
    longitude = models.DecimalField(
        max_digits=9, decimal_places=6, null=True, blank=True
    )
    image = models.ImageField(
        upload_to="cities/%Y/%m/",
        blank=True,
        null=True,
        validators=[validate_image_file],
    )

    class Meta:
        verbose_name_plural = "Cities"
        ordering: ClassVar[list[str]] = ["name"]
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.CheckConstraint(
                condition=Q(price_per_night__gt=Decimal("0.00")),
                name="city_price_per_night_gt_zero",
            ),
            models.CheckConstraint(
                condition=Q(rating__gte=Decimal("1.00"))
                & Q(rating__lte=Decimal("5.00")),
                name="city_rating_between_1_and_5",
            ),
        ]

    def save(self, *args: Any, **kwargs: Any) -> None:
        if not self.slug:
            self.slug = slugify(f"{self.name}-{self.country.slug}")
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.name}, {self.country.name}"
