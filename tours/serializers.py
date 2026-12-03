"""DRF serializers for Naviora Travel tour search API."""

from typing import ClassVar

from django.urls import reverse
from rest_framework import serializers

from tours.models import Tour


class TourSearchSerializer(serializers.ModelSerializer):
    """Read-only serializer for tour cards returned by /api/v1/tours/."""

    country = serializers.CharField(source="country.name", read_only=True)
    cities = serializers.SerializerMethodField()
    tour_type_display = serializers.CharField(
        source="get_tour_type_display", read_only=True
    )
    transport_display = serializers.CharField(
        source="get_transport_display", read_only=True
    )
    url = serializers.SerializerMethodField()
    image_url = serializers.SerializerMethodField()

    class Meta:
        model = Tour
        fields: ClassVar[tuple[str, ...]] = (
            "public_id",
            "slug",
            "url",
            "title",
            "country",
            "cities",
            "price",
            "duration_days",
            "duration_nights",
            "rating",
            "max_guests",
            "available_slots",
            "tour_type",
            "tour_type_display",
            "transport",
            "transport_display",
            "image_url",
        )
        read_only_fields = fields

    def get_cities(self, obj: Tour) -> list[str]:
        return [stop.city.name for stop in obj.route_stops.all()]

    def get_url(self, obj: Tour) -> str:
        return reverse("tours:detail", kwargs={"slug": obj.slug})

    def get_image_url(self, obj: Tour) -> str:
        return obj.display_image_url
