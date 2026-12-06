"""Authoritative server-side pricing engine for Custom Tour Builder."""

from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from django.core.exceptions import ValidationError
from django.utils import timezone

from accounts.models import GuideProfile
from locations.models import City
from tours.models import Tour

TRANSPORT_BASE_COSTS: dict[str, Decimal] = {
    Tour.TransportType.PLANE: Decimal("220.00"),
    Tour.TransportType.TRAIN: Decimal("95.00"),
    Tour.TransportType.BUS: Decimal("55.00"),
    Tour.TransportType.CAR: Decimal("80.00"),
    Tour.TransportType.SHIP: Decimal("160.00"),
}

ACTIVITY_UNIT_PRICE = Decimal("35.00")
AMENITY_NIGHTLY_PRICE = Decimal("20.00")
MAX_CUSTOM_TOUR_NIGHTS = 60


def calculate_custom_tour_price(
    *,
    city: City,
    start_date: date,
    end_date: date,
    adults: int,
    children: int = 0,
    transport: str = Tour.TransportType.PLANE,
    activities: list[str] | None = None,
    amenities: list[str] | None = None,
    guide: GuideProfile | None = None,
) -> dict[str, Any]:
    """Compute itemized custom tour estimate strictly on the server."""
    nights = (end_date - start_date).days
    if start_date < timezone.localdate():
        raise ValidationError("The start date cannot be in the past.")
    if nights < 1 or nights > MAX_CUSTOM_TOUR_NIGHTS:
        raise ValidationError(
            f"Trip duration must be between 1 and {MAX_CUSTOM_TOUR_NIGHTS} nights."
        )
    if not 1 <= adults <= 30:
        raise ValidationError("Adults must be between 1 and 30.")
    if not 0 <= children <= 20:
        raise ValidationError("Children must be between 0 and 20.")
    if transport not in TRANSPORT_BASE_COSTS:
        raise ValidationError("Unsupported transport option.")
    if guide is not None and (
        guide.is_suspended
        or not guide.user.is_active
        or not guide.countries.filter(pk=city.country_id).exists()
    ):
        raise ValidationError("Selected guide is not available for this destination.")

    def validate_options(selected: list[str], options: Any, label: str) -> None:
        if not isinstance(options, list):
            raise ValidationError(f"Invalid {label} configuration for this destination.")
        allowed = set()
        for option in options:
            value = option.get("id") or option.get("label") if isinstance(option, dict) else option
            if not isinstance(value, str) or not value:
                raise ValidationError(f"Invalid {label} configuration for this destination.")
            allowed.add(value)
        if len(selected) != len(set(selected)) or not set(selected).issubset(allowed):
            raise ValidationError(f"Invalid or duplicate {label} selected.")

    activities = activities or []
    amenities = amenities or []
    validate_options(activities, city.activities, "activities")
    validate_options(amenities, city.amenities, "amenities")

    paying_guests = Decimal(adults) + Decimal("0.5") * Decimal(children)
    travelers_count = adults + children

    accommodation = (city.price_per_night * Decimal(nights) * paying_guests).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    transport_cost = (
        TRANSPORT_BASE_COSTS[transport] * Decimal(travelers_count)
    ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    activities_cost = (
        ACTIVITY_UNIT_PRICE * Decimal(len(activities)) * Decimal(travelers_count)
    ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    amenities_cost = (
        AMENITY_NIGHTLY_PRICE * Decimal(len(amenities)) * Decimal(nights)
    ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    guide_cost = (
        (guide.daily_rate * Decimal(nights)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if guide is not None
        else Decimal("0.00")
    )

    total = (
        accommodation + transport_cost + activities_cost + amenities_cost + guide_cost
    ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    if total > Decimal("99999999.99"):
        raise ValidationError("The total price exceeds the supported amount.")

    return {
        "nights": nights,
        "accommodation": str(accommodation),
        "transport_cost": str(transport_cost),
        "activities_cost": str(activities_cost),
        "amenities_cost": str(amenities_cost),
        "guide_cost": str(guide_cost),
        "total_price": str(total),
    }
