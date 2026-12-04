"""Baseline infrastructure, template, and security tests."""

from django.conf import settings
from django.test import TestCase
from django.urls import reverse


class InfrastructureSecurityTests(TestCase):
    """Verify health endpoint, base templates, and security headers."""

    def test_home_page_renders_base_layout(self) -> None:
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "home.html")
        self.assertTemplateUsed(response, "base.html")
        self.assertTemplateUsed(response, "partials/header.html")
        self.assertTemplateUsed(response, "partials/footer.html")
        self.assertContains(response, "Naviora")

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


    def test_openapi_schema_and_swagger_docs_return_ok(self) -> None:
        schema_resp = self.client.get(reverse("api_schema"))
        self.assertEqual(schema_resp.status_code, 200)
        docs_resp = self.client.get(reverse("api_docs"))
        self.assertEqual(docs_resp.status_code, 200)
