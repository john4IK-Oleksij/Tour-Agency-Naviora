"""Views for the interactive Custom Tour Builder."""

from decimal import Decimal
from typing import Any, cast

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views import View
from django.views.generic import DetailView

from accounts.models import GuideProfile
from custom_tours.models import CustomTourRequest
from custom_tours.pricing import calculate_custom_tour_price
from custom_tours.serializers import (
    CustomTourEstimateData,
    CustomTourEstimateSerializer,
)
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
                "activities": c.activities,
                "amenities": c.amenities,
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
            "today": timezone.localdate().isoformat(),
        }

    def get(self, request: HttpRequest) -> HttpResponse:
        return render(request, self.template_name, self._base_context())

    def post(self, request: HttpRequest) -> HttpResponse:
        context = self._base_context()
        context["form_data"] = request.POST
        context["selected_activities"] = request.POST.getlist("activities")
        context["selected_amenities"] = request.POST.getlist("amenities")
        serializer = CustomTourEstimateSerializer(data={
            "city_slug": request.POST.get("city_slug", ""),
            "start_date": request.POST.get("start_date", ""),
            "end_date": request.POST.get("end_date", ""),
            "adults": request.POST.get("adults", ""),
            "children": request.POST.get("children", "0"),
            "transport": request.POST.get("transport", ""),
            "activities": request.POST.getlist("activities"),
            "amenities": request.POST.getlist("amenities"),
            "guide_slug": request.POST.get("guide_slug", ""),
        })
        if not serializer.is_valid():
            messages.error(request, f"Please check the form: {serializer.errors}")
            return render(request, self.template_name, context, status=400)
        data = cast(CustomTourEstimateData, serializer.validated_data)
        notes = request.POST.get("notes", "").strip()
        if len(notes) > 2000:
            messages.error(request, "Notes cannot exceed 2000 characters.")
            return render(request, self.template_name, context, status=400)
        city = City.objects.filter(slug=data["city_slug"]).first()
        if city is None:
            messages.error(request, "The selected destination is not available.")
            return render(request, self.template_name, context, status=400)

        guide: GuideProfile | None = None
        guide_slug = data.get("guide_slug")
        if guide_slug:
            guide = GuideProfile.objects.filter(slug=guide_slug).first()
            if guide is None:
                messages.error(request, "The selected guide is not available.")
                return render(request, self.template_name, context, status=400)

        try:
            breakdown = calculate_custom_tour_price(
                city=city,
                start_date=data["start_date"],
                end_date=data["end_date"],
                adults=data["adults"],
                children=data["children"],
                transport=data["transport"],
                activities=data["activities"],
                amenities=data["amenities"],
                guide=guide,
            )
        except ValidationError as exc:
            messages.error(request, exc.messages[0] if exc.messages else str(exc))
            return render(request, self.template_name, context, status=400)

        custom_req = CustomTourRequest.objects.create(
            user=request.user if request.user.is_authenticated else None,
            destination_city=city,
            start_date=data["start_date"],
            end_date=data["end_date"],
            adults=data["adults"],
            children=data["children"],
            transport=data["transport"],
            selected_activities=data["activities"],
            selected_amenities=data["amenities"],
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
