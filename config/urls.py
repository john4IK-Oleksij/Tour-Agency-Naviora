"""URL configuration for Naviora Travel."""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.http import HttpRequest, JsonResponse
from django.urls import include, path
from django.views.generic import TemplateView
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from blog.api import NewsletterSubscribeAPIView
from blog.views import AboutView, ContactView
from bookings.api import PromoValidateAPIView
from custom_tours.api import CustomTourEstimateAPIView
from tours.api import TourSearchAPIView, WishlistToggleAPIView
from tours.views import HomeView

admin.site.site_header = "Naviora Travel — Admin Panel"
admin.site.site_title = "Naviora Travel Admin"
admin.site.index_title = "Travel Agency Operations"


def health_check(request: HttpRequest) -> JsonResponse:
    """Lightweight health endpoint for readiness checks."""
    return JsonResponse({"status": "ok", "service": "naviora-travel"})


urlpatterns = [
    path("", HomeView.as_view(), name="home"),
    path("tours/", include("tours.urls")),
    path("guides/", include("accounts.guide_urls")),
    path("build-tour/", include("custom_tours.urls")),
    path("bookings/", include("bookings.urls")),
    path("blog/", include("blog.urls")),
    path("about/", AboutView.as_view(), name="about"),
    path("contact/", ContactView.as_view(), name="contact"),
    path("api/v1/schema/", SpectacularAPIView.as_view(), name="api_schema"),
    path(
        "api/v1/docs/",
        SpectacularSwaggerView.as_view(url_name="api_schema"),
        name="api_docs",
    ),
    path("api/v1/tours/", TourSearchAPIView.as_view(), name="api_tour_search"),
    path(
        "api/v1/wishlist/toggle/",
        WishlistToggleAPIView.as_view(),
        name="api_wishlist_toggle",
    ),
    path(
        "api/v1/custom-tours/estimate/",
        CustomTourEstimateAPIView.as_view(),
        name="api_custom_tour_estimate",
    ),
    path(
        "api/v1/newsletter/subscribe/",
        NewsletterSubscribeAPIView.as_view(),
        name="api_newsletter_subscribe",
    ),
    path(
        "api/v1/promo/validate/",
        PromoValidateAPIView.as_view(),
        name="api_promo_validate",
    ),
    path("accounts/", include("accounts.urls")),
    path("admin/", admin.site.urls),
    path("health/", health_check, name="health_check"),
]

if settings.DEBUG:
    urlpatterns += [
        path("404/", TemplateView.as_view(template_name="404.html"), name="preview_404"),
    ]
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
