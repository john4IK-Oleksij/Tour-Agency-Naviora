"""Idempotent management command to import ready-made tours from a JSON file."""

import json
from decimal import Decimal
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import transaction
from django.utils.text import slugify

from locations.models import City, Country
from tours.models import Tour, TourCity

TOUR_TYPE_MAP: dict[str, str] = {
    "cultural": Tour.TourType.CULTURAL,
    "adventure": Tour.TourType.ADVENTURE,
    "relax": Tour.TourType.RELAX,
    "beach": Tour.TourType.RELAX,
    "gastro": Tour.TourType.GASTRO,
    "food": Tour.TourType.GASTRO,
    "family": Tour.TourType.FAMILY,
    "city break": Tour.TourType.CITY_BREAK,
    "city_break": Tour.TourType.CITY_BREAK,
}

TRANSPORT_MAP: dict[str, str] = {
    "plane": Tour.TransportType.PLANE,
    "flight": Tour.TransportType.PLANE,
    "train": Tour.TransportType.TRAIN,
    "bus": Tour.TransportType.BUS,
    "car": Tour.TransportType.CAR,
    "ship": Tour.TransportType.SHIP,
    "ferry": Tour.TransportType.SHIP,
}


class Command(BaseCommand):
    help = "Import ready-made tours and city route stops from a tours JSON file."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument(
            "--file",
            type=str,
            required=True,
            help="Absolute or relative path to tours.json",
        )

    @transaction.atomic
    def handle(self, *args: Any, **options: Any) -> None:
        file_path = Path(options["file"]).resolve()
        if not file_path.exists():
            raise CommandError(f"File not found: {file_path}")

        tours_data = json.loads(file_path.read_text(encoding="utf-8"))
        imported_count = 0

        for item in tours_data:
            country_key = slugify(item.get("country", ""))
            country = Country.objects.filter(slug=country_key).first()
            if country is None:
                continue

            raw_types = item.get("tourType") or []
            first_type = (
                raw_types[0].lower()
                if isinstance(raw_types, list) and raw_types
                else str(raw_types).lower()
            )
            tour_type = TOUR_TYPE_MAP.get(first_type, Tour.TourType.CULTURAL)

            raw_transport = item.get("transport") or []
            first_transport = (
                raw_transport[0].lower()
                if isinstance(raw_transport, list) and raw_transport
                else str(raw_transport).lower()
            )
            transport = TRANSPORT_MAP.get(first_transport, Tour.TransportType.PLANE)

            price = max(Decimal("0.01"), Decimal(str(item.get("price") or 500)))
            rating = min(
                Decimal("5.00"),
                max(Decimal("1.00"), Decimal(str(item.get("rating") or 4.7))),
            )

            tour, _ = Tour.objects.update_or_create(
                title=item["title"],
                country=country,
                defaults={
                    "description": item.get("description", ""),
                    "price": price,
                    "duration_days": max(1, int(item.get("durationDays") or 3)),
                    "duration_nights": max(0, int(item.get("durationNights") or 2)),
                    "max_guests": max(1, int(item.get("maxGuests") or 10)),
                    "available_slots": max(1, int(item.get("maxGuests") or 10)),
                    "tour_type": tour_type,
                    "transport": transport,
                    "includes": item.get("includes", []),
                    "excludes": item.get("excludes", []),
                    "amenities": item.get("amenities", []),
                    "itinerary": item.get("itinerary", []),
                    "rating": rating,
                    "is_active": True,
                },
            )

            for idx, city_name in enumerate(item.get("cities") or [], start=1):
                city = City.objects.filter(
                    country=country, name__iexact=str(city_name)
                ).first()
                if city is None:
                    city = City.objects.filter(slug=slugify(str(city_name))).first()
                if city is not None:
                    TourCity.objects.update_or_create(
                        tour=tour,
                        city=city,
                        defaults={"order": idx},
                    )

            imported_count += 1

        self.stdout.write(
            self.style.SUCCESS(f"Imported {imported_count} ready-made tours.")
        )
