"""Views for the interactive Custom Tour Builder."""

from datetime import date
from decimal import Decimal
from typing import Any

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views import View
from django.views.generic import DetailView

from accounts.models import GuideProfile
from custom_tours.models import CustomTourRequest
from custom_tours.pricing import calculate_custom_tour_price
from locations.models import City
from tours.models import Tour


class CustomTourBuilderView(View):
    """Interactive step-by-step Custom Tour Builder with live server-side estimate."""

    template_name = "custom_tours/builder.html"

    def _base_context(self) -> dict[str, Any]:
        cities = list(City.objects.select_related("country").order_by("name"))
        guides = list(
            GuideProfile.objects.filter(is_suspended=False, user__is_active=True)
            .select_related("user")
            .prefetch_related("countries")
            .order_by("-rating")
        )
        country_guides_map: dict[int, list[str]] = {}
        for g in guides:
            for country in g.countries.all():
                country_guides_map.setdefault(country.pk, []).append(g.slug)

        cities_meta = {
            c.slug: {
                "name": c.name,
                "country": c.country.name,
                "price_per_night": str(c.price_per_night),
                "activities": c.activities or ["Sightseeing", "Food Tour", "Museum"],
                "amenities": c.amenities or ["Wi-Fi", "Breakfast", "Airport Transfer"],
                "guide_slugs": country_guides_map.get(c.country_id, []),
            }
            for c in cities
        }
        return {
            "active_nav": "builder",
            "cities": cities,
            "guides": guides,
            "transports": Tour.TransportType.choices,
            "cities_meta": cities_meta,
        }

    def get(self, request: HttpRequest) -> HttpResponse:
        return render(request, self.template_name, self._base_context())

    def post(self, request: HttpRequest) -> HttpResponse:
        city_slug = request.POST.get("city_slug", "").strip()
        city = get_object_or_404(City, slug=city_slug)

        try:
            start_date = date.fromisoformat(request.POST.get("start_date", ""))
            end_date = date.fromisoformat(request.POST.get("end_date", ""))
            adults = int(request.POST.get("adults", "1"))
            children = int(request.POST.get("children", "0"))
        except (ValueError, TypeError):
            messages.error(request, "Please enter valid dates and guest counts.")
            return render(request, self.template_name, self._base_context(), status=400)

        transport = request.POST.get("transport", Tour.TransportType.PLANE).strip()
        activities = request.POST.getlist("activities")
        amenities = request.POST.getlist("amenities")
        notes = request.POST.get("notes", "").strip()[:2000]

        guide: GuideProfile | None = None
        guide_slug = request.POST.get("guide_slug", "").strip()
        if guide_slug:
            guide = get_object_or_404(GuideProfile, slug=guide_slug)

        try:
            breakdown = calculate_custom_tour_price(
                city=city,
                start_date=start_date,
                end_date=end_date,
                adults=adults,
                children=children,
                transport=transport,
                activities_count=len(activities),
                amenities_count=len(amenities),
                guide=guide,
            )
        except ValidationError as exc:
            messages.error(request, exc.messages[0] if exc.messages else str(exc))
            return render(request, self.template_name, self._base_context(), status=400)

        custom_req = CustomTourRequest.objects.create(
            user=request.user if request.user.is_authenticated else None,
            destination_city=city,
            start_date=start_date,
            end_date=end_date,
            adults=adults,
            children=children,
            transport=transport,
            selected_activities=activities,
            selected_amenities=amenities,
            preferred_guide=guide,
            estimated_price=Decimal(breakdown["total_price"]),
            notes=notes,
            status=CustomTourRequest.Status.SUBMITTED,
        )
        messages.success(request, "Your custom tour request has been submitted!")
        return redirect("custom_tours:submitted", public_id=custom_req.public_id)


class CustomTourSubmittedView(DetailView):
    """Confirmation page for a submitted CustomTourRequest by public_id."""

    model = CustomTourRequest
    template_name = "custom_tours/submitted.html"
    context_object_name = "custom_request"
    slug_field = "public_id"
    slug_url_kwarg = "public_id"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["active_nav"] = "builder"
        return context
