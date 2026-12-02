"""URL configuration for Naviora Travel."""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import render
from django.urls import path


def home_view(request: HttpRequest) -> HttpResponse:
    """Render the Naviora Travel home shell."""
    return render(request, "home.html", {"active_nav": "home"})


def health_check(request: HttpRequest) -> JsonResponse:
    """Lightweight health endpoint for readiness checks."""
    return JsonResponse({"status": "ok", "service": "naviora-travel"})


urlpatterns = [
    path("", home_view, name="home"),
    path("admin/", admin.site.urls),
    path("health/", health_check, name="health_check"),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
