"""Authentication views with brute-force rate limiting and token invalidation."""

import logging
from datetime import datetime, timezone
from typing import Any, ClassVar

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.views import LoginView, LogoutView, PasswordChangeView
from django.core.cache import cache
from django.http import HttpRequest, HttpResponse, HttpResponseBase
from django.shortcuts import render
from django.urls import reverse_lazy
from django.views.generic import CreateView

from accounts.forms import TravelerRegistrationForm
from accounts.models import User

security_logger = logging.getLogger("django.security")

LOGIN_RATE_LIMIT_MAX_ATTEMPTS = 5
LOGIN_RATE_LIMIT_WINDOW_SECONDS = 300  # 5 minutes


def _get_client_ip(request: HttpRequest) -> str:
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return str(request.META.get("REMOTE_ADDR", "unknown"))


class RegisterView(CreateView):
    """Public traveler registration view."""

    model = User
    form_class = TravelerRegistrationForm
    template_name = "accounts/register.html"
    success_url = reverse_lazy("home")

    def form_valid(self, form: TravelerRegistrationForm) -> HttpResponse:
        response = super().form_valid(form)
        if self.object is not None:
            login(self.request, self.object)
            messages.success(
                self.request,
                "Account created successfully! Welcome to Naviora Travel.",
            )
        return response


class RateLimitedLoginView(LoginView):
    """Web login view protected against brute-force attacks (5 attempts / 5 min)."""

    template_name = "accounts/login.html"
    redirect_authenticated_user = True

    def _cache_key(self, request: HttpRequest) -> str:
        return f"naviora:login_attempts:{_get_client_ip(request)}"

    def post(
        self,
        request: HttpRequest,
        *args: Any,
        **kwargs: Any,
    ) -> HttpResponseBase:
        cache_key = self._cache_key(request)
        attempts: int = cache.get(cache_key, 0)
        if attempts >= LOGIN_RATE_LIMIT_MAX_ATTEMPTS:
            security_logger.warning(
                "Brute-force lockout (HTTP 429) for IP=%s username=%s",
                _get_client_ip(request),
                request.POST.get("username", ""),
            )
            return render(
                request,
                self.template_name,
                {
                    "form": self.get_form(),
                    "rate_limited": True,
                },
                status=429,
            )
        return super().post(request, *args, **kwargs)

    def form_invalid(self, form: Any) -> HttpResponse:
        cache_key = self._cache_key(self.request)
        attempts: int = cache.get(cache_key, 0) + 1
        cache.set(cache_key, attempts, timeout=LOGIN_RATE_LIMIT_WINDOW_SECONDS)
        security_logger.warning(
            "Failed login attempt (%s/%s) for IP=%s username=%s",
            attempts,
            LOGIN_RATE_LIMIT_MAX_ATTEMPTS,
            _get_client_ip(self.request),
            self.request.POST.get("username", ""),
        )
        return super().form_invalid(form)

    def form_valid(self, form: Any) -> HttpResponse:
        cache.delete(self._cache_key(self.request))
        messages.success(self.request, "You have signed in successfully.")
        return super().form_valid(form)


class SecureLogoutView(LogoutView):
    """POST-only logout view for CSRF safety."""

    http_method_names: ClassVar[list[str]] = ["post", "options"]


class SecurePasswordChangeView(LoginRequiredMixin, PasswordChangeView):
    """Password change view that invalidates older JWT/API tokens via tokens_valid_from."""

    template_name = "accounts/password_change.html"
    success_url = reverse_lazy("home")

    def form_valid(self, form: Any) -> HttpResponse:
        response = super().form_valid(form)
        user = self.request.user
        if isinstance(user, User):
            user.tokens_valid_from = datetime.now(timezone.utc)
            user.save(update_fields=["tokens_valid_from"])
        messages.success(
            self.request,
            "Password updated. Previous API sessions have been invalidated.",
        )
        return response
