"""Home, Tour Catalog, Tour Detail, and Tour Gallery views."""

from decimal import Decimal
from typing import Any, ClassVar

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import transaction
from django.db.models import Avg, QuerySet
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.views import View
from django.views.generic import DetailView, ListView, TemplateView

from blog.models import Article
from bookings.models import Booking
from locations.models import City
from tours.models import Tour, TourReview, WishlistItem

ALLOWED_SORT_OPTIONS: dict[str, str] = {
    "newest": "-created_at",
    "price_asc": "price",
    "price_desc": "-price",
    "rating": "-rating",
}


class HomeView(TemplateView):
    """Render Naviora Travel home page with live tours and destinations from DB."""

    template_name = "home.html"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["active_nav"] = "home"
        context["featured_tours"] = (
            Tour.objects.filter(is_active=True)
            .select_related("country")
            .prefetch_related("route_stops__city")[:8]
        )
        context["popular_cities"] = City.objects.select_related("country").order_by(
            "-rating"
        )[:4]
        context["latest_articles"] = Article.objects.filter(is_published=True)[:3]
        context["search_cities"] = [
            {
                "name": c.name,
                "country": c.country.name,
                "transport": [str(t).lower() for t in (c.transport_options or [])],
            }
            for c in City.objects.select_related("country").order_by("name")
        ]
        context["transports"] = Tour.TransportType.choices
        return context


class TourListView(ListView):
    """Paginated, filterable, and sortable catalog of active tours."""

    model = Tour
    template_name = "tours/tour_list.html"
    context_object_name = "tours"
    paginate_by = 8

    allowed_tour_types: ClassVar[set[str]] = {c[0] for c in Tour.TourType.choices}
    allowed_transports: ClassVar[set[str]] = {c[0] for c in Tour.TransportType.choices}

    def get_queryset(self) -> QuerySet[Tour]:
        qs = (
            Tour.objects.filter(is_active=True)
            .select_related("country")
            .prefetch_related("route_stops__city")
        )
        tour_type = self.request.GET.get("tour_type", "").strip()
        if tour_type in self.allowed_tour_types:
            qs = qs.filter(tour_type=tour_type)

        transport = self.request.GET.get("transport", "").strip()
        if transport in self.allowed_transports:
            qs = qs.filter(transport=transport)

        sort_key = self.request.GET.get("sort", "newest").strip()
        order_by = ALLOWED_SORT_OPTIONS.get(sort_key, "-created_at")
        return qs.order_by(order_by)

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        selected_type = self.request.GET.get("tour_type", "")
        selected_transport = self.request.GET.get("transport", "")
        selected_sort = self.request.GET.get("sort", "newest")

        type_labels = dict(Tour.TourType.choices)
        transport_labels = dict(Tour.TransportType.choices)
        sort_labels = {
            "newest": "Newest",
            "price_asc": "Price: Low to High",
            "price_desc": "Price: High to Low",
            "rating": "Top Rated",
        }

        context["active_nav"] = "tours"
        context["tour_types"] = Tour.TourType.choices
        context["transports"] = Tour.TransportType.choices
        context["sort_choices"] = list(sort_labels.items())
        context["selected_tour_type"] = selected_type
        context["selected_tour_type_label"] = type_labels.get(
            selected_type, "All types"
        )
        context["selected_transport"] = selected_transport
        context["selected_transport_label"] = transport_labels.get(
            selected_transport, "All transport"
        )
        context["selected_sort"] = selected_sort
        context["selected_sort_label"] = sort_labels.get(selected_sort, "Newest")
        return context


class TourDetailView(DetailView):
    """Detailed view of a single active tour by slug-shortuuid."""

    model = Tour
    template_name = "tours/tour_detail.html"
    context_object_name = "tour"
    slug_field = "slug"
    slug_url_kwarg = "slug"

    def get_queryset(self) -> QuerySet[Tour]:
        return (
            Tour.objects.filter(is_active=True)
            .select_related("country")
            .prefetch_related(
                "route_stops__city",
                "guides__user",
                "gallery",
                "reviews__user",
            )
        )

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        tour: Tour = self.object  # type: ignore[assignment]
        user = self.request.user
        can_review = False
        if user.is_authenticated:
            can_review = Booking.objects.filter(
                user=user,
                tour=tour,
                status=Booking.Status.COMPLETED,
            ).exists()
        reviews_count = tour.reviews.count()
        context["active_nav"] = "tours"
        context["active_guides"] = tour.guides.filter(is_suspended=False).select_related(
            "user"
        )
        context["can_review"] = can_review
        context["reviews_count"] = reviews_count
        context["display_rating"] = tour.rating if reviews_count > 0 else Decimal("0.0")
        context["is_wishlisted"] = (
            user.is_authenticated
            and WishlistItem.objects.filter(user=user, tour=tour).exists()
        )
        context["related_tours"] = (
            Tour.objects.filter(is_active=True)
            .exclude(pk=tour.pk)
            .select_related("country")
            .order_by("-rating", "price")[:4]
        )
        return context


class TourGalleryView(DetailView):
    """Full photo gallery view for an active tour."""

    model = Tour
    template_name = "tours/tour_gallery.html"
    context_object_name = "tour"
    slug_field = "slug"
    slug_url_kwarg = "slug"

    def get_queryset(self) -> QuerySet[Tour]:
        return (
            Tour.objects.filter(is_active=True)
            .select_related("country")
            .prefetch_related("gallery")
        )

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["active_nav"] = "tours"
        return context


class WishlistListView(LoginRequiredMixin, ListView):
    """Display the authenticated traveler's saved wishlist tours."""

    model = Tour
    template_name = "tours/wishlist.html"
    context_object_name = "tours"

    def get_queryset(self) -> QuerySet[Tour]:
        return (
            Tour.objects.filter(
                is_active=True,
                wishlisted_by__user=self.request.user,
            )
            .select_related("country")
            .prefetch_related("route_stops__city")
            .order_by("-wishlisted_by__created_at")
        )

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["active_nav"] = "tours"
        return context


class TourReviewCreateView(LoginRequiredMixin, View):
    """Create or update a traveler review (only after a COMPLETED booking for this tour)."""

    def post(self, request: HttpRequest, slug: str) -> HttpResponse:
        tour = get_object_or_404(Tour, slug=slug, is_active=True)
        has_completed_trip = Booking.objects.filter(
            user=request.user,
            tour=tour,
            status=Booking.Status.COMPLETED,
        ).exists()
        if not has_completed_trip:
            messages.error(
                request,
                "Only travelers who have completed this tour can leave a review.",
            )
            return redirect("tours:detail", slug=tour.slug)

        try:
            rating = int(request.POST.get("rating", "5"))
        except (ValueError, TypeError):
            rating = 0
        comment = request.POST.get("comment", "").strip()[:1500]

        if not (1 <= rating <= 5) or not comment:
            messages.error(request, "Please select a rating (1–5) and write a comment.")
            return redirect("tours:detail", slug=tour.slug)

        with transaction.atomic():
            TourReview.objects.update_or_create(
                tour=tour,
                user=request.user,
                defaults={"rating": rating, "comment": comment},
            )
            avg_rating = TourReview.objects.filter(tour=tour).aggregate(
                avg=Avg("rating")
            )["avg"]
            if avg_rating is not None:
                tour.rating = Decimal(str(avg_rating)).quantize(Decimal("0.01"))
                tour.save(update_fields=["rating", "updated_at"])

        messages.success(request, "Thank you! Your review has been published.")
        return redirect("tours:detail", slug=tour.slug)
