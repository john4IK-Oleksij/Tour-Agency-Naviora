"""URL configuration for Naviora Travel."""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.http import HttpRequest, JsonResponse
from django.urls import include, path

from tours.api import TourSearchAPIView
from tours.views import HomeView


def health_check(request: HttpRequest) -> JsonResponse:
    """Lightweight health endpoint for readiness checks."""
    return JsonResponse({"status": "ok", "service": "naviora-travel"})


urlpatterns = [
    path("", HomeView.as_view(), name="home"),
    path("tours/", include("tours.urls")),
    path("guides/", include("accounts.guide_urls")),
    path("api/v1/tours/", TourSearchAPIView.as_view(), name="api_tour_search"),
    path("accounts/", include("accounts.urls")),
    path("admin/", admin.site.urls),
    path("health/", health_check, name="health_check"),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
