"""Security, RBAC, and authentication tests for Iteration 3."""

from decimal import Decimal

from django.core.cache import cache
from django.db import IntegrityError
from django.test import TestCase
from django.urls import reverse

from accounts.models import GuideProfile, User


class AccountsSecurityTests(TestCase):
    """Verify registration, RBAC, rate-limited login, and token invalidation."""

    def setUp(self) -> None:
        cache.clear()
        self.user_password = "StrongTestPassword!2026"
        self.traveler = User.objects.create_user(
            username="traveler_test",
            email="traveler@example.com",
            password=self.user_password,
            role=User.Role.TRAVELER,
        )

    def test_register_prevents_role_mass_assignment(self) -> None:
        response = self.client.post(
            reverse("accounts:register"),
            {
                "username": "new_traveler",
                "email": "new_traveler@example.com",
                "phone": "+380501234567",
                "is_subscribed": True,
                "role": User.Role.ADMIN,
                "is_staff": True,
                "is_superuser": True,
                "password1": "StrongPass!2026",
                "password2": "StrongPass!2026",
            },
        )
        self.assertRedirects(response, reverse("home"))
        created = User.objects.get(username="new_traveler")
        self.assertEqual(created.role, User.Role.TRAVELER)
        self.assertFalse(created.is_staff)
        self.assertFalse(created.is_superuser)
        self.assertTrue(created.is_subscribed)

    def test_login_rate_limiting_blocks_after_five_failures(self) -> None:
        login_url = reverse("accounts:login")
        for _ in range(5):
            resp = self.client.post(
                login_url,
                {"username": "traveler_test", "password": "WrongPassword!"},
            )
            self.assertEqual(resp.status_code, 200)

        blocked = self.client.post(
            login_url,
            {"username": "traveler_test", "password": self.user_password},
        )
        self.assertEqual(blocked.status_code, 429)

    def test_password_change_updates_tokens_valid_from(self) -> None:
        self.client.force_login(self.traveler)
        self.assertIsNone(self.traveler.tokens_valid_from)

        response = self.client.post(
            reverse("accounts:password_change"),
            {
                "old_password": self.user_password,
                "new_password1": "UpdatedStrongPass!2026",
                "new_password2": "UpdatedStrongPass!2026",
            },
        )
        self.assertRedirects(response, reverse("home"))
        self.traveler.refresh_from_db()
        self.assertIsNotNone(self.traveler.tokens_valid_from)

    def test_guide_profile_generates_slug_and_enforces_constraints(self) -> None:
        guide_user = User.objects.create_user(
            username="guide_user",
            email="guide@example.com",
            password=self.user_password,
            role=User.Role.GUIDE,
        )
        profile = GuideProfile.objects.create(
            user=guide_user,
            daily_rate=Decimal("150.00"),
            rating=Decimal("4.90"),
        )
        self.assertTrue(profile.slug.startswith("guide_user-") or "guide" in profile.slug)
        self.assertEqual(profile.contact_email, "guide@example.com")

        with self.assertRaises(IntegrityError):
            GuideProfile.objects.filter(pk=profile.pk).update(daily_rate=Decimal("0.00"))


class GuidePublicViewsTests(TestCase):
    """Verify GuideListView and GuideDetailView hide suspended guides."""

    def setUp(self) -> None:
        self.active_user = User.objects.create_user(
            username="active_guide",
            email="active_guide@example.com",
            password="StrongPassword!2026",
            role=User.Role.GUIDE,
        )
        self.active_guide = GuideProfile.objects.create(
            user=self.active_user,
            bio="Expert in European art.",
            languages=["English", "Ukrainian"],
            is_suspended=False,
        )
        self.suspended_user = User.objects.create_user(
            username="suspended_guide",
            email="suspended_guide@example.com",
            password="StrongPassword!2026",
            role=User.Role.GUIDE,
        )
        self.suspended_guide = GuideProfile.objects.create(
            user=self.suspended_user,
            is_suspended=True,
            suspension_reason="Moderation review",
        )

    def test_guide_list_shows_only_active_guides(self) -> None:
        resp = self.client.get("/guides/")
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "active_guide")
        self.assertNotContains(resp, "suspended_guide")

    def test_guide_detail_404_for_suspended_guide(self) -> None:
        ok_resp = self.client.get(f"/guides/{self.active_guide.slug}/")
        self.assertEqual(ok_resp.status_code, 200)
        self.assertContains(ok_resp, "Expert in European art.")

        blocked_resp = self.client.get(f"/guides/{self.suspended_guide.slug}/")
        self.assertEqual(blocked_resp.status_code, 404)
