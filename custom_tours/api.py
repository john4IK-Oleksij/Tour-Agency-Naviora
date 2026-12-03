"""DRF API endpoint for live server-side Custom Tour price estimation."""

from typing import ClassVar

from django.core.exceptions import ValidationError as DjangoValidationError
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import GuideProfile
from custom_tours.pricing import calculate_custom_tour_price
from custom_tours.serializers import CustomTourEstimateSerializer
from locations.models import City


class CustomTourEstimateAPIView(APIView):
    """Compute authoritative server-side custom tour estimate."""

    permission_classes: ClassVar[list[type[AllowAny]]] = [AllowAny]

    def post(self, request: Request) -> Response:
        serializer = CustomTourEstimateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        city = get_object_or_404(City, slug=data["city_slug"])
        guide: GuideProfile | None = None
        guide_slug = data.get("guide_slug")
        if guide_slug:
            guide = get_object_or_404(GuideProfile, slug=guide_slug)

        try:
            breakdown = calculate_custom_tour_price(
                city=city,
                start_date=data["start_date"],
                end_date=data["end_date"],
                adults=data["adults"],
                children=data["children"],
                transport=data["transport"],
                activities_count=len(data.get("activities") or []),
                amenities_count=len(data.get("amenities") or []),
                guide=guide,
            )
        except DjangoValidationError as exc:
            return Response(
                {"detail": exc.messages[0] if exc.messages else str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            {
                "city": city.name,
                "country": city.country.name,
                **breakdown,
            },
            status=status.HTTP_200_OK,
        )
