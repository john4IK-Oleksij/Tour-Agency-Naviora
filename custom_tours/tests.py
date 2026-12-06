"""Tests for CustomTourRequest model and server-side pricing API."""

from datetime import date
from decimal import Decimal

from django.db import IntegrityError
from django.test import TestCase
from django.utils import timezone

from accounts.models import GuideProfile, User
from custom_tours.models import CustomTourRequest
from locations.models import City, Continent, Country


class CustomTourPricingTests(TestCase):
    """Verify server-side custom tour calculator, constraints, and suspended guide block."""

    def setUp(self) -> None:
        self.continent = Continent.objects.create(name="Europe")
        self.country = Country.objects.create(continent=self.continent, name="Italy")
        self.rome = City.objects.create(
            country=self.country,
            name="Rome",
            slug="rome",
            price_per_night=Decimal("100.00"),
            activities=["Museum", "Food Tour"],
            amenities=["Wi-Fi"],
        )
        self.guide_user = User.objects.create_user(
            username="ct_guide",
            email="ct_guide@example.com",
            password="StrongPassword!2026",
            role=User.Role.GUIDE,
        )
        self.guide = GuideProfile.objects.create(
            user=self.guide_user,
            daily_rate=Decimal("120.00"),
            is_suspended=False,
        )
        self.guide.countries.add(self.country)

    def test_estimate_api_calculates_exact_server_price(self) -> None:
        resp = self.client.post(
            "/api/v1/custom-tours/estimate/",
            {
                "city_slug": "rome",
                "start_date": "2027-06-01",
                "end_date": "2027-06-04",
                "adults": 2,
                "children": 0,
                "transport": "train",
                "activities": ["Museum", "Food Tour"],
                "amenities": ["Wi-Fi"],
                "guide_slug": self.guide.slug,
            },
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        # 3 nights * 100 * 2 = 600 accommodation
        # train 95 * 2 = 190
        # 2 activities * 35 * 2 = 140
        # 1 amenity * 20 * 3 = 60
        # guide 120 * 3 = 360 -> total = 1350.00
        self.assertEqual(data["nights"], 3)
        self.assertEqual(data["total_price"], "1350.00")

    def test_estimate_api_rejects_suspended_guide(self) -> None:
        self.guide.is_suspended = True
        self.guide.save(update_fields=["is_suspended"])
        resp = self.client.post(
            "/api/v1/custom-tours/estimate/",
            {
                "city_slug": "rome",
                "start_date": "2027-06-01",
                "end_date": "2027-06-04",
                "adults": 1,
                "guide_slug": self.guide.slug,
            },
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 400)

    def test_estimate_rejects_past_dates_and_unavailable_options(self) -> None:
        from datetime import timedelta

        today = timezone.localdate()
        payload = {
            "city_slug": "rome",
            "start_date": str(today + timedelta(days=1)),
            "end_date": str(today + timedelta(days=2)),
            "adults": 1,
        }
        for update in (
            {"start_date": str(today - timedelta(days=1))},
            {"activities": ["Unknown"]},
            {"activities": ["Museum", "Museum"]},
            {"amenities": ["Unknown"]},
        ):
            with self.subTest(update=update):
                resp = self.client.post(
                    "/api/v1/custom-tours/estimate/",
                    {**payload, **update},
                    content_type="application/json",
                )
                self.assertEqual(resp.status_code, 400)

    def test_invalid_builder_preserves_selections_and_reports_missing_guide(self) -> None:
        from datetime import timedelta

        payload = {
            "city_slug": "rome",
            "start_date": str(timezone.localdate() + timedelta(days=1)),
            "end_date": str(timezone.localdate() + timedelta(days=2)),
            "adults": "1",
            "children": "0",
            "transport": "train",
            "activities": ["Museum"],
            "amenities": ["Wi-Fi"],
            "guide_slug": "missing-guide",
            "notes": "Keep these notes",
        }
        response = self.client.post("/build-tour/", payload)
        self.assertContains(response, "selected guide is not available", status_code=400)
        self.assertEqual(response.context["selected_activities"], ["Museum"])
        self.assertEqual(response.context["selected_amenities"], ["Wi-Fi"])
        self.assertContains(response, "Keep these notes", status_code=400)
        response = self.client.post(
            "/api/v1/custom-tours/estimate/", payload, content_type="application/json"
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(CustomTourRequest.objects.count(), 0)

    def test_db_constraint_rejects_end_date_before_start_date(self) -> None:
        with self.assertRaises(IntegrityError):
            CustomTourRequest.objects.create(
                destination_city=self.rome,
                start_date=date(2027, 6, 5),
                end_date=date(2027, 6, 3),
                adults=1,
                estimated_price=Decimal("300.00"),
            )


    def test_builder_page_get_and_post_submission(self) -> None:
        get_resp = self.client.get("/build-tour/")
        self.assertEqual(get_resp.status_code, 200)
        self.assertContains(get_resp, "Build Your Custom Tour")

        post_resp = self.client.post(
            "/build-tour/",
            {
                "city_slug": "rome",
                "start_date": "2027-07-01",
                "end_date": "2027-07-04",
                "adults": "2",
                "children": "0",
                "transport": "train",
                "activities": ["Museum"],
                "amenities": ["Wi-Fi"],
                "guide_slug": self.guide.slug,
                "estimated_price": "1.00",  # forged client price must be ignored
            },
        )
        self.assertEqual(post_resp.status_code, 302)
        created = CustomTourRequest.objects.get()
        self.assertEqual(created.estimated_price, Decimal("1280.00"))
