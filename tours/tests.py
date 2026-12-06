"""Tests for Tour, TourCity, TourReview, and WishlistItem models."""

from decimal import Decimal

from django.db import IntegrityError, transaction
from django.test import TestCase

from accounts.models import User
from locations.models import City, Continent, Country
from tours.models import Tour, TourCity, TourReview, WishlistItem


class ToursModelTests(TestCase):
    """Verify tour slug generation, DB constraints, route ordering, and wishlist."""

    def setUp(self) -> None:
        self.continent = Continent.objects.create(name="Europe")
        self.country = Country.objects.create(continent=self.continent, name="Italy")
        self.rome = City.objects.create(
            country=self.country,
            name="Rome",
            price_per_night=Decimal("120.00"),
        )
        self.florence = City.objects.create(
            country=self.country,
            name="Florence",
            price_per_night=Decimal("110.00"),
        )
        self.tour = Tour.objects.create(
            title="Classic Italy Grand Tour",
            description="Explore Rome and Florence with local experts.",
            country=self.country,
            price=Decimal("899.00"),
            duration_days=5,
            duration_nights=4,
            max_guests=12,
            available_slots=8,
        )
        self.traveler = User.objects.create_user(
            username="tour_tester",
            email="tour_tester@example.com",
            password="StrongPassword!2026",
        )

    def test_tour_generates_slug_with_short_uuid(self) -> None:
        self.assertTrue(self.tour.slug.startswith("classic-italy-grand-tour-"))
        self.assertEqual(self.tour.slug[-8:], str(self.tour.public_id)[:8])

    def test_tour_price_constraint_rejects_zero(self) -> None:
        with self.assertRaises(IntegrityError):
            Tour.objects.filter(pk=self.tour.pk).update(price=Decimal("0.00"))

    def test_tour_route_city_ordering(self) -> None:
        TourCity.objects.create(tour=self.tour, city=self.florence, order=2)
        TourCity.objects.create(tour=self.tour, city=self.rome, order=1)
        stops = list(self.tour.route_stops.values_list("city__name", flat=True))
        self.assertEqual(stops, ["Rome", "Florence"])

    def test_wishlist_and_review_uniqueness(self) -> None:
        WishlistItem.objects.create(user=self.traveler, tour=self.tour)
        with self.assertRaises(IntegrityError), transaction.atomic():
            WishlistItem.objects.create(user=self.traveler, tour=self.tour)

        TourReview.objects.create(
            tour=self.tour,
            user=self.traveler,
            rating=5,
            comment="Unforgettable trip!",
        )
        with self.assertRaises(IntegrityError), transaction.atomic():
            TourReview.objects.create(
                tour=self.tour,
                user=self.traveler,
                rating=4,
                comment="Duplicate review",
            )


class TourCatalogViewTests(TestCase):
    """Verify HomeView and TourListView filtering, sorting, and active-only visibility."""

    def setUp(self) -> None:
        self.continent = Continent.objects.create(name="Europe")
        self.country = Country.objects.create(continent=self.continent, name="France")
        self.active_tour = Tour.objects.create(
            title="Paris Art & Wine",
            description="Discover Paris.",
            country=self.country,
            price=Decimal("750.00"),
            duration_days=4,
            duration_nights=3,
            tour_type=Tour.TourType.GASTRO,
            transport=Tour.TransportType.TRAIN,
            is_active=True,
        )
        self.inactive_tour = Tour.objects.create(
            title="Draft Hidden Tour",
            description="Not published yet.",
            country=self.country,
            price=Decimal("500.00"),
            duration_days=2,
            duration_nights=1,
            is_active=False,
        )

    def test_home_shows_only_active_tours(self) -> None:
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Paris Art &amp; Wine")
        self.assertNotContains(response, "Draft Hidden Tour")

    def test_tour_list_filters_and_ignores_invalid_sort(self) -> None:
        response = self.client.get(
            "/tours/",
            {"tour_type": "gastro", "transport": "train", "sort": "DROP TABLE"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Paris Art &amp; Wine")
        self.assertNotContains(response, "Draft Hidden Tour")


    def test_tour_detail_and_gallery_views(self) -> None:
        detail_resp = self.client.get(f"/tours/{self.active_tour.slug}/")
        self.assertEqual(detail_resp.status_code, 200)
        self.assertContains(detail_resp, "Paris Art &amp; Wine")

        gallery_resp = self.client.get(f"/tours/{self.active_tour.slug}/gallery/")
        self.assertEqual(gallery_resp.status_code, 200)

        hidden_resp = self.client.get(f"/tours/{self.inactive_tour.slug}/")
        self.assertEqual(hidden_resp.status_code, 404)


class TourSearchAPITests(TestCase):
    """Verify GET /api/v1/tours/ search filters and validation."""

    def setUp(self) -> None:
        self.continent = Continent.objects.create(name="Europe")
        self.country = Country.objects.create(continent=self.continent, name="France")
        self.paris = City.objects.create(
            country=self.country,
            name="Paris",
            price_per_night=Decimal("150.00"),
        )
        self.tour = Tour.objects.create(
            title="Paris Weekend",
            description="Romantic getaway.",
            country=self.country,
            price=Decimal("600.00"),
            duration_days=3,
            duration_nights=2,
            max_guests=6,
            rating=Decimal("4.90"),
            transport=Tour.TransportType.TRAIN,
            is_active=True,
        )
        TourCity.objects.create(tour=self.tour, city=self.paris, order=1)

    def test_search_rejects_non_finite_or_excessive_price(self) -> None:
        for value in ("NaN", "Infinity", "999999999999999"):
            with self.subTest(value=value):
                response = self.client.get("/api/v1/tours/", {"max_price": value})
                self.assertEqual(response.status_code, 400)

    def test_search_by_city_and_budget(self) -> None:
        resp = self.client.get(
            "/api/v1/tours/",
            {"city": "Paris", "max_price": "700", "guests": "4"},
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]["title"], "Paris Weekend")
        self.assertEqual(data[0]["cities"], ["Paris"])

    def test_search_rejects_invalid_max_price(self) -> None:
        resp = self.client.get("/api/v1/tours/", {"max_price": "-50"})
        self.assertEqual(resp.status_code, 400)


class WishlistAndReviewTests(TestCase):
    """Verify Wishlist toggle API, Wishlist page, and TourReview rating recalculation."""

    def setUp(self) -> None:
        self.user = User.objects.create_user(
            username="rev_user",
            email="rev@example.com",
            password="StrongPassword!2026",
        )
        self.continent = Continent.objects.create(name="Europe")
        self.country = Country.objects.create(continent=self.continent, name="Italy")
        self.tour = Tour.objects.create(
            title="Venice Canals",
            description="Gondola adventure.",
            country=self.country,
            price=Decimal("500.00"),
            duration_days=3,
            duration_nights=2,
            rating=Decimal("5.00"),
            is_active=True,
        )

    def test_wishlist_toggle_api_and_page(self) -> None:
        self.client.force_login(self.user)
        add_resp = self.client.post(
            "/api/v1/wishlist/toggle/",
            {"tour_slug": self.tour.slug},
            content_type="application/json",
        )
        self.assertEqual(add_resp.status_code, 200)
        self.assertTrue(add_resp.json()["wishlisted"])

        page_resp = self.client.get("/tours/wishlist/")
        self.assertEqual(page_resp.status_code, 200)
        self.assertContains(page_resp, "Venice Canals")

        rem_resp = self.client.post(
            "/api/v1/wishlist/toggle/",
            {"tour_slug": self.tour.slug},
            content_type="application/json",
        )
        self.assertFalse(rem_resp.json()["wishlisted"])

    def test_review_creation_recalculates_tour_rating(self) -> None:
        from datetime import date

        from bookings.models import Booking

        self.client.force_login(self.user)
        # Without a completed booking, review is rejected
        self.client.post(
            f"/tours/{self.tour.slug}/review/",
            {"rating": "3", "comment": "Unverified attempt."},
        )
        self.tour.refresh_from_db()
        self.assertEqual(self.tour.rating, Decimal("5.00"))

        # With a completed booking, review is accepted and updates rating
        Booking.objects.create(
            user=self.user,
            tour=self.tour,
            start_date=date(2026, 5, 1),
            adults=1,
            total_guests=1,
            traveler_name="Rev User",
            traveler_email="rev@example.com",
            total_price=Decimal("500.00"),
            status=Booking.Status.COMPLETED,
        )
        resp = self.client.post(
            f"/tours/{self.tour.slug}/review/",
            {"rating": "3", "comment": "Good trip overall."},
        )
        self.assertEqual(resp.status_code, 302)
        self.tour.refresh_from_db()
        self.assertEqual(self.tour.rating, Decimal("3.00"))
