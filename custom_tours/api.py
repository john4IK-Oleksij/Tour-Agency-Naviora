"""DRF API endpoint for live server-side Custom Tour price estimation."""

from typing import ClassVar, cast

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import GuideProfile
from custom_tours.pricing import calculate_custom_tour_price
from custom_tours.serializers import (
    CustomTourEstimateData,
    CustomTourEstimateSerializer,
)
from locations.models import City


class CustomTourEstimateAPIView(APIView):
    """Compute authoritative server-side custom tour estimate."""

    permission_classes: ClassVar[list[type[AllowAny]]] = [AllowAny]

    def post(self, request: Request) -> Response:
        serializer = CustomTourEstimateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = cast(CustomTourEstimateData, serializer.validated_data)

        city = City.objects.filter(slug=data["city_slug"]).first()
        if city is None:
            return Response({"detail": "The selected destination is not available."}, status=400)
        guide: GuideProfile | None = None
        guide_slug = data.get("guide_slug")
        if guide_slug:
            guide = GuideProfile.objects.filter(slug=guide_slug).first()
            if guide is None:
                return Response({"detail": "The selected guide is not available."}, status=400)

        try:
            breakdown = calculate_custom_tour_price(
                city=city,
                start_date=data["start_date"],
                end_date=data["end_date"],
                adults=data["adults"],
                children=data["children"],
                transport=data["transport"],
                activities=data.get("activities") or [],
                amenities=data.get("amenities") or [],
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
