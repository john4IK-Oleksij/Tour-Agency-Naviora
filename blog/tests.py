"""Tests for Blog, About, Contact, and GDPR account deletion."""

from smtplib import SMTPServerDisconnected
from unittest.mock import patch

from django.core import mail
from django.db import DatabaseError
from django.test import TestCase, override_settings

from accounts.models import User
from blog.models import Article, ContactInquiry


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

    @override_settings(
        EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
        CONTACT_NOTIFICATION_EMAIL="manager@example.com",
    )
    def test_contact_saved_and_manager_notified(self) -> None:
        response = self.client.post("/contact/", {
            "name": "Visitor", "email": "visitor@example.com", "message": "Hello"
        }, follow=True)
        self.assertContains(response, "Your message was saved.")
        self.assertEqual(ContactInquiry.objects.get().message, "Hello")
        self.assertEqual(mail.outbox[0].to, ["manager@example.com"])

    @override_settings(
        EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
        CONTACT_NOTIFICATION_EMAIL="manager@example.com",
    )
    def test_contact_survives_mail_failure_and_invalid_input_is_preserved(self) -> None:
        with patch("blog.views.EmailMessage.send", side_effect=SMTPServerDisconnected):
            response = self.client.post("/contact/", {
                "name": "Visitor", "email": "visitor@example.com", "message": "Hello"
            }, follow=True)
        self.assertContains(response, "message was saved, but notification is unavailable")
        self.assertEqual(ContactInquiry.objects.count(), 1)
        response = self.client.post("/contact/", {
            "name": "Visitor", "email": "invalid", "message": "Keep this"
        })
        self.assertContains(response, "Enter a valid email address", status_code=400)
        self.assertContains(response, "Keep this", status_code=400)
        self.assertEqual(ContactInquiry.objects.count(), 1)

    def test_contact_database_failure_does_not_claim_success(self) -> None:
        with patch("blog.forms.ContactForm.save", side_effect=DatabaseError("test")):
            response = self.client.post("/contact/", {
                "name": "Visitor", "email": "visitor@example.com", "message": "Hello"
            })
        self.assertContains(response, "could not be saved", status_code=503)
        self.assertEqual(ContactInquiry.objects.count(), 0)
