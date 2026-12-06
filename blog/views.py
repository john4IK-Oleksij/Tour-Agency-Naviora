"""Blog, About, and Contact views."""

import logging
from smtplib import SMTPException
from typing import Any

from django.conf import settings
from django.contrib import messages
from django.core.exceptions import ImproperlyConfigured
from django.core.mail import EmailMessage
from django.db import DatabaseError
from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.views import View
from django.views.generic import DetailView, ListView, TemplateView

from blog.forms import ContactForm
from blog.models import Article

logger = logging.getLogger("naviora")


class BlogListView(ListView):
    """Paginated list of published travel blog articles."""

    model = Article
    template_name = "blog/blog_list.html"
    context_object_name = "articles"
    paginate_by = 8

    def get_queryset(self) -> QuerySet[Article]:
        return Article.objects.filter(is_published=True).select_related("author")

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["active_nav"] = "blog"
        return context


class BlogDetailView(DetailView):
    """Single published blog article view by slug-shortuuid."""

    model = Article
    template_name = "blog/blog_detail.html"
    context_object_name = "article"
    slug_field = "slug"
    slug_url_kwarg = "slug"

    def get_queryset(self) -> QuerySet[Article]:
        return Article.objects.filter(is_published=True).select_related("author")

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["active_nav"] = "blog"
        return context


class AboutView(TemplateView):
    """About Naviora Travel page."""

    template_name = "pages/about.html"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["active_nav"] = "about"
        return context


class ContactView(View):
    """Persist contact inquiries before attempting a manager notification."""

    template_name = "pages/contact.html"

    def get(self, request: HttpRequest) -> HttpResponse:
        return render(request, self.template_name, {
            "active_nav": "contact", "form": ContactForm()
        })

    def post(self, request: HttpRequest) -> HttpResponse:
        form = ContactForm(request.POST)
        if not form.is_valid():
            return render(request, self.template_name, {
                "active_nav": "contact", "form": form
            }, status=400)
        try:
            inquiry = form.save()
        except DatabaseError as exc:
            logger.error("Contact inquiry could not be saved: %s", type(exc).__name__)
            messages.error(request, "Your message could not be saved. Please try again later.")
            return render(request, self.template_name, {
                "active_nav": "contact", "form": form
            }, status=503)
        messages.success(request, "Your message was saved.")
        try:
            if not settings.CONTACT_NOTIFICATION_EMAIL:
                raise ValueError("Contact notification recipient is not configured.")
            if settings.EMAIL_BACKEND in {
                "django.core.mail.backends.console.EmailBackend",
                "django.core.mail.backends.dummy.EmailBackend",
            }:
                raise ValueError("Email backend does not deliver messages.")
            sent = EmailMessage(
                subject="[Naviora] New contact inquiry",
                body=(
                    f"Name: {inquiry.name}\nEmail: {inquiry.email}\n\n{inquiry.message}"
                ),
                to=[settings.CONTACT_NOTIFICATION_EMAIL],
            ).send(fail_silently=False)
            if sent != 1:
                raise SMTPException("Provider did not accept the notification.")
        except (OSError, SMTPException, ValueError, ImproperlyConfigured) as exc:
            logger.warning(
                "Contact inquiry %s saved; notification failed: %s",
                inquiry.pk, type(exc).__name__,
            )
            messages.warning(request, "The message was saved, but notification is unavailable.")
        return redirect("contact")
