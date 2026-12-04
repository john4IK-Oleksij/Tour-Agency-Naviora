"""Tests for Blog, About, Contact, and GDPR account deletion."""

from django.test import TestCase

from accounts.models import User
from blog.models import Article


class BlogAndInfoPagesTests(TestCase):
    """Verify Blog list/detail, About, Contact, and GDPR anonymization."""

    def test_blog_about_and_contact_pages(self) -> None:
        article = Article.objects.create(
            title="Top 5 Hidden Gems in Europe",
            excerpt="Explore lesser-known European towns.",
            content="Full story content here.",
            is_published=True,
        )
        self.assertEqual(self.client.get("/blog/").status_code, 200)
        detail_resp = self.client.get(f"/blog/{article.slug}/")
        self.assertEqual(detail_resp.status_code, 200)
        self.assertContains(detail_resp, "Top 5 Hidden Gems in Europe")
        self.assertEqual(self.client.get("/about/").status_code, 200)
        self.assertEqual(self.client.get("/contact/").status_code, 200)

    def test_gdpr_account_deletion_anonymizes_pii(self) -> None:
        user = User.objects.create_user(
            username="gdpr_user",
            email="gdpr@example.com",
            password="StrongPassword!2026",
            phone="+380501234567",
        )
        self.client.force_login(user)
        resp = self.client.post("/accounts/delete-account/")
        self.assertRedirects(resp, "/")
        user.refresh_from_db()
        self.assertFalse(user.is_active)
        self.assertTrue(user.username.startswith("deleted_"))
        self.assertTrue(user.email.endswith("@naviora.local"))
        self.assertEqual(user.phone, "")
        self.assertFalse(user.has_usable_password())
