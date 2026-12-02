"""Baseline infrastructure and security tests for Iteration 1."""

from django.conf import settings
from django.test import TestCase
from django.urls import reverse


class InfrastructureSecurityTests(TestCase):
    """Verify health endpoint and baseline security headers."""

    def test_health_endpoint_returns_ok(self) -> None:
        response = self.client.get(reverse("health_check"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {"status": "ok", "service": "naviora-travel"},
        )

    def test_security_headers_are_present(self) -> None:
        response = self.client.get(reverse("health_check"))
        self.assertEqual(response.headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(response.headers.get("X-Frame-Options"), "DENY")

    def test_cookie_security_defaults(self) -> None:
        self.assertTrue(settings.SESSION_COOKIE_HTTPONLY)
        self.assertTrue(settings.CSRF_COOKIE_HTTPONLY)
        self.assertEqual(settings.SESSION_COOKIE_SAMESITE, "Lax")
        self.assertEqual(settings.CSRF_COOKIE_SAMESITE, "Lax")
