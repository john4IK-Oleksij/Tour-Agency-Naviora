"""Tests for locations models, DB constraints, and import_locations command."""

import json
import tempfile
from decimal import Decimal
from pathlib import Path

from django.core.management import call_command
from django.db import IntegrityError
from django.test import TestCase

from accounts.models import GuideProfile, User
from locations.models import City, Continent, Country


class LocationsTests(TestCase):
    """Verify geographical models, constraints, guide link, and JSON importer."""

    def setUp(self) -> None:
        self.continent = Continent.objects.create(name="Europe")
        self.country = Country.objects.create(
            continent=self.continent,
            name="Italy",
            code="IT",
        )
        self.city = City.objects.create(
            country=self.country,
            name="Rome",
            price_per_night=Decimal("120.00"),
            rating=Decimal("4.80"),
            transport_options=["Plane", "Train"],
            activities=["Sightseeing", "Food Tour"],
        )

    def test_city_price_constraint_rejects_zero(self) -> None:
        with self.assertRaises(IntegrityError):
            City.objects.filter(pk=self.city.pk).update(price_per_night=Decimal("0.00"))

    def test_city_rating_constraint_rejects_out_of_range(self) -> None:
        with self.assertRaises(IntegrityError):
            City.objects.filter(pk=self.city.pk).update(rating=Decimal("5.50"))

    def test_guide_profile_links_to_cities(self) -> None:
        guide_user = User.objects.create_user(
            username="rome_guide",
            email="rome_guide@example.com",
            password="StrongPassword!2026",
            role=User.Role.GUIDE,
        )
        profile = GuideProfile.objects.create(user=guide_user)
        profile.cities.add(self.city)
        self.assertIn(self.city, profile.cities.all())

    def test_import_locations_command_is_idempotent(self) -> None:
        payload = {
            "continents": [
                {
                    "id": "asia",
                    "name": "Asia",
                    "countries": [
                        {
                            "id": "japan",
                            "name": "Japan",
                            "flag": "jp.svg",
                            "cities": [
                                {
                                    "id": "kyoto",
                                    "name": "Kyoto",
                                    "pricePerNight": 145,
                                    "rating": 4.9,
                                    "transport": ["Plane", "Train"],
                                    "activities": ["Temples"],
                                    "amenities": ["Wi-Fi"],
                                    "coordinates": {"lat": 35.0116, "lng": 135.7681},
                                }
                            ],
                        }
                    ],
                }
            ]
        }
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_file = Path(tmp_dir) / "location.json"
            tmp_file.write_text(json.dumps(payload), encoding="utf-8")

            call_command("import_locations", file=str(tmp_file))
            call_command("import_locations", file=str(tmp_file))

        kyoto = City.objects.get(slug="kyoto")
        self.assertEqual(kyoto.country.code, "JP")
        self.assertEqual(kyoto.price_per_night, Decimal("145.00"))
        self.assertEqual(City.objects.filter(slug="kyoto").count(), 1)
