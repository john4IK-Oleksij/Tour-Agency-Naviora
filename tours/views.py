"""Home and Tour Catalog views."""

from typing import Any, ClassVar

from django.db.models import QuerySet
from django.views.generic import ListView, TemplateView

from locations.models import City
from tours.models import Tour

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
            .prefetch_related("route_stops__city")[:6]
        )
        context["popular_cities"] = City.objects.select_related("country").order_by(
            "-rating"
        )[:6]
        return context


class TourListView(ListView):
    """Paginated, filterable, and sortable catalog of active tours."""

    model = Tour
    template_name = "tours/tour_list.html"
    context_object_name = "tours"
    paginate_by = 9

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
        context["active_nav"] = "tours"
        context["tour_types"] = Tour.TourType.choices
        context["transports"] = Tour.TransportType.choices
        context["selected_tour_type"] = self.request.GET.get("tour_type", "")
        context["selected_transport"] = self.request.GET.get("transport", "")
        context["selected_sort"] = self.request.GET.get("sort", "newest")
        return context
