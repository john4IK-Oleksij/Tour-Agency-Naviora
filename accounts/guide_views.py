"""Public Tour Guide catalog and profile views."""

from typing import Any

from django.db.models import Q, QuerySet
from django.views.generic import DetailView, ListView

from accounts.models import GuideProfile
from locations.models import City


class GuideListView(ListView):
    """Directory of active (non-suspended) tour guides."""

    model = GuideProfile
    template_name = "guides/guide_list.html"
    context_object_name = "guides"
    paginate_by = 8

    def get_queryset(self) -> QuerySet[GuideProfile]:
        qs = (
            GuideProfile.objects.filter(is_suspended=False, user__is_active=True)
            .select_related("user")
            .prefetch_related("cities__country", "tours")
            .order_by("-rating", "-experience_years")
        )
        city_slug = self.request.GET.get("city", "").strip()
        if city_slug:
            qs = qs.filter(cities__slug=city_slug).distinct()

        q = self.request.GET.get("q", "").strip()
        if q:
            qs = qs.filter(
                Q(user__username__icontains=q)
                | Q(user__first_name__icontains=q)
                | Q(user__last_name__icontains=q)
                | Q(bio__icontains=q)
            ).distinct()
        return qs

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["active_nav"] = "guides"
        context["cities"] = City.objects.select_related("country").order_by("name")
        context["selected_city"] = self.request.GET.get("city", "")
        context["search_query"] = self.request.GET.get("q", "")
        return context


class GuideDetailView(DetailView):
    """Public profile of an active tour guide by slug-shortuuid."""

    model = GuideProfile
    template_name = "guides/guide_detail.html"
    context_object_name = "guide"
    slug_field = "slug"
    slug_url_kwarg = "slug"

    def get_queryset(self) -> QuerySet[GuideProfile]:
        return (
            GuideProfile.objects.filter(is_suspended=False, user__is_active=True)
            .select_related("user")
            .prefetch_related("cities__country", "tours__country")
        )

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        guide: GuideProfile = self.object  # type: ignore[assignment]
        context["active_nav"] = "guides"
        context["guide_tours"] = guide.tours.filter(is_active=True).select_related(
            "country"
        )
        return context
