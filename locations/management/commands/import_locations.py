"""Idempotent management command to import geographical data from a JSON file."""

import json
from decimal import Decimal
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import transaction
from django.utils.text import slugify

from locations.models import City, Continent, Country


class Command(BaseCommand):
    help = "Import Continents, Countries, and Cities from a location JSON file."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument(
            "--file",
            type=str,
            required=True,
            help="Absolute or relative path to location.json",
        )

    @transaction.atomic
    def handle(self, *args: Any, **options: Any) -> None:
        file_path = Path(options["file"]).resolve()
        if not file_path.exists():
            raise CommandError(f"File not found: {file_path}")

        data = json.loads(file_path.read_text(encoding="utf-8"))
        continents_data = data.get("continents", [])

        continents_count = 0
        countries_count = 0
        cities_count = 0

        for cont in continents_data:
            cont_slug = slugify(cont.get("id") or cont["name"])
            continent, _ = Continent.objects.update_or_create(
                slug=cont_slug,
                defaults={
                    "name": cont["name"],
                    "description": cont.get("description", ""),
                },
            )
            continents_count += 1

            for country_item in cont.get("countries", []):
                country_slug = slugify(country_item.get("id") or country_item["name"])
                flag = country_item.get("flag", "")
                code = Path(flag).stem.upper()[:10] if flag else ""
                country, _ = Country.objects.update_or_create(
                    slug=country_slug,
                    defaults={
                        "continent": continent,
                        "name": country_item["name"],
                        "code": code,
                        "description": country_item.get("description", ""),
                    },
                )
                countries_count += 1

                for city_item in country_item.get("cities", []):
                    city_slug = slugify(city_item.get("id") or city_item["name"])
                    raw_price = city_item.get("pricePerNight") or 100
                    price = max(Decimal("0.01"), Decimal(str(raw_price)))
                    raw_rating = city_item.get("rating") or 4.5
                    rating = min(
                        Decimal("5.00"),
                        max(Decimal("1.00"), Decimal(str(raw_rating))),
                    )
                    coords = city_item.get("coordinates") or {}
                    lat = (
                        Decimal(str(coords["lat"]))
                        if coords.get("lat") is not None
                        else None
                    )
                    lng = (
                        Decimal(str(coords["lng"]))
                        if coords.get("lng") is not None
                        else None
                    )

                    City.objects.update_or_create(
                        slug=city_slug,
                        defaults={
                            "country": country,
                            "name": city_item["name"],
                            "description": city_item.get("description", ""),
                            "price_per_night": price,
                            "rating": rating,
                            "transport_options": city_item.get("transport", []),
                            "activities": city_item.get("activities", []),
                            "amenities": city_item.get("amenities", []),
                            "latitude": lat,
                            "longitude": lng,
                        },
                    )
                    cities_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Imported {continents_count} continents, "
                f"{countries_count} countries, {cities_count} cities."
            )
        )
