"""Traveler personal cabinet: Profile dashboard and Settings views (IDOR-safe)."""

from typing import Any

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.views import View
from django.views.generic import TemplateView

from accounts.forms import ProfileUpdateForm
from accounts.models import GuideInquiry, User
from bookings.models import Booking
from custom_tours.models import CustomTourRequest


class ProfileDashboardView(LoginRequiredMixin, TemplateView):
    """Personal cabinet showing traveler bookings or guide assigned trips & inquiries."""

    template_name = "accounts/profile.html"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        user = self.request.user
        context["bookings"] = (
            Booking.objects.filter(user=user)
            .select_related("tour__country", "guide__user")
            .order_by("-created_at")
        )
        context["custom_requests"] = (
            CustomTourRequest.objects.filter(user=user)
            .select_related("destination_city__country", "preferred_guide__user")
            .order_by("-created_at")
        )
        if isinstance(user, User) and user.role == User.Role.GUIDE:
            context["assigned_bookings"] = (
                Booking.objects.filter(guide__user=user)
                .select_related("tour__country", "user")
                .order_by("-created_at")
            )
            context["direct_inquiries"] = (
                GuideInquiry.objects.filter(guide__user=user).order_by("-created_at")[:20]
            )
        return context


class ProfileSettingsView(LoginRequiredMixin, View):
    """Edit own profile info, avatar, and newsletter preference."""

    template_name = "accounts/settings.html"

    def get(self, request: HttpRequest) -> HttpResponse:
        form = ProfileUpdateForm(instance=request.user)
        return render(request, self.template_name, {"form": form})

    def post(self, request: HttpRequest) -> HttpResponse:
        form = ProfileUpdateForm(request.POST, request.FILES, instance=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, "Your profile settings have been updated.")
            return redirect("accounts:profile")
        return render(request, self.template_name, {"form": form}, status=400)


class GDPRDeleteAccountView(LoginRequiredMixin, View):
    """GDPR-compliant account deletion: anonymizes PII while preserving Booking history."""

    def post(self, request: HttpRequest) -> HttpResponse:
        import logging
        import uuid

        from django.contrib.auth import logout

        from accounts.models import User

        security_logger = logging.getLogger("django.security")
        user = request.user
        if not isinstance(user, User):
            return redirect("home")

        anon_token = uuid.uuid4().hex[:12]
        original_id = user.pk
        anon_username = f"deleted_{anon_token}"

        user.username = anon_username
        user.email = f"anonymized_{anon_token}@naviora.local"
        user.first_name = ""
        user.last_name = ""
        user.phone = ""
        user.avatar = None
        user.is_subscribed = False
        user.is_active = False
        user.set_unusable_password()
        user.save()

        security_logger.info(
            "GDPR deletion: user=%s anonymized to %s",
            original_id,
            anon_username,
        )
        logout(request)
        messages.success(
            request,
            "Your profile has been permanently anonymized and deactivated under GDPR.",
        )
        return redirect("home")
