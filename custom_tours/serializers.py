"""DRF serializers for Custom Tour Builder price estimation."""

from datetime import date
from typing import NotRequired, TypedDict

from rest_framework import serializers

from tours.models import Tour


class CustomTourEstimateData(TypedDict):
    city_slug: str
    start_date: date
    end_date: date
    adults: int
    children: int
    transport: str
    activities: list[str]
    amenities: list[str]
    guide_slug: NotRequired[str | None]


class CustomTourEstimateSerializer(serializers.Serializer):
    """Input payload for POST /api/v1/custom-tours/estimate/."""

    city_slug = serializers.SlugField()
    start_date = serializers.DateField()
    end_date = serializers.DateField()
    adults = serializers.IntegerField(min_value=1, max_value=30, default=1)
    children = serializers.IntegerField(min_value=0, max_value=20, default=0)
    transport = serializers.ChoiceField(
        choices=Tour.TransportType.choices,
        default=Tour.TransportType.PLANE,
    )
    activities = serializers.ListField(
        child=serializers.CharField(max_length=80),
        required=False,
        default=list,
        max_length=100,
    )
    amenities = serializers.ListField(
        child=serializers.CharField(max_length=80),
        required=False,
        default=list,
        max_length=100,
    )
    guide_slug = serializers.SlugField(required=False, allow_blank=True, allow_null=True)
