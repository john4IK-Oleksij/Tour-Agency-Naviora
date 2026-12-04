"""URL routes for accounts app."""

from django.urls import path

from accounts.profile_views import (
    GDPRDeleteAccountView,
    ProfileDashboardView,
    ProfileSettingsView,
)
from accounts.views import (
    RateLimitedLoginView,
    RegisterView,
    SecureLogoutView,
    SecurePasswordChangeView,
)

app_name = "accounts"

urlpatterns = [
    path("register/", RegisterView.as_view(), name="register"),
    path("login/", RateLimitedLoginView.as_view(), name="login"),
    path("logout/", SecureLogoutView.as_view(), name="logout"),
    path("profile/", ProfileDashboardView.as_view(), name="profile"),
    path("settings/", ProfileSettingsView.as_view(), name="settings"),
    path("delete-account/", GDPRDeleteAccountView.as_view(), name="delete_account"),
    path(
        "password-change/",
        SecurePasswordChangeView.as_view(),
        name="password_change",
    ),
]
