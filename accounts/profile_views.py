"""Traveler personal cabinet: Profile dashboard and Settings views (IDOR-safe)."""

from typing import Any

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.views import View
from django.views.generic import TemplateView

from accounts.forms import ProfileUpdateForm
from bookings.models import Booking
from custom_tours.models import CustomTourRequest


class ProfileDashboardView(LoginRequiredMixin, TemplateView):
    """Personal cabinet showing only the authenticated user's bookings and custom requests."""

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
