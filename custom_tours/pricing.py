"""Authoritative server-side pricing engine for Custom Tour Builder."""

from datetime import date
from decimal import Decimal
from typing import Any

from django.core.exceptions import ValidationError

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
    activities_count: int = 0,
    amenities_count: int = 0,
    guide: GuideProfile | None = None,
) -> dict[str, Any]:
    """Compute itemized custom tour estimate strictly on the server."""
    nights = (end_date - start_date).days
    if nights < 1 or nights > MAX_CUSTOM_TOUR_NIGHTS:
        raise ValidationError(
            f"Trip duration must be between 1 and {MAX_CUSTOM_TOUR_NIGHTS} nights."
        )
    if adults < 1:
        raise ValidationError("At least 1 adult traveler is required.")
    if children < 0:
        raise ValidationError("Children count cannot be negative.")
    if transport not in TRANSPORT_BASE_COSTS:
        raise ValidationError("Unsupported transport option.")
    if guide is not None and guide.is_suspended:
        raise ValidationError("Selected guide is currently unavailable.")

    paying_guests = Decimal(adults) + Decimal("0.5") * Decimal(children)
    travelers_count = adults + children

    accommodation = (city.price_per_night * Decimal(nights) * paying_guests).quantize(
        Decimal("0.01")
    )
    transport_cost = (
        TRANSPORT_BASE_COSTS[transport] * Decimal(travelers_count)
    ).quantize(Decimal("0.01"))
    activities_cost = (
        ACTIVITY_UNIT_PRICE * Decimal(max(0, activities_count)) * Decimal(travelers_count)
    ).quantize(Decimal("0.01"))
    amenities_cost = (
        AMENITY_NIGHTLY_PRICE * Decimal(max(0, amenities_count)) * Decimal(nights)
    ).quantize(Decimal("0.01"))
    guide_cost = (
        (guide.daily_rate * Decimal(nights)).quantize(Decimal("0.01"))
        if guide is not None
        else Decimal("0.00")
    )

    total = (
        accommodation + transport_cost + activities_cost + amenities_cost + guide_cost
    ).quantize(Decimal("0.01"))

    return {
        "nights": nights,
        "accommodation": str(accommodation),
        "transport_cost": str(transport_cost),
        "activities_cost": str(activities_cost),
        "amenities_cost": str(amenities_cost),
        "guide_cost": str(guide_cost),
        "total_price": str(total),
    }
