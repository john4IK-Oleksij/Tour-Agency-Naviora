"""DRF search API for ready-made tours (GET /api/v1/tours/)."""

from decimal import Decimal, InvalidOperation
from typing import ClassVar

from django.db.models import Q, QuerySet
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.generics import ListAPIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from tours.models import Tour, WishlistItem
from tours.serializers import TourSearchSerializer
from tours.views import ALLOWED_SORT_OPTIONS


class TourSearchAPIView(ListAPIView):
    """Search active tours by route city, transport, tour type, max price, rating, and guests."""

    serializer_class = TourSearchSerializer
    permission_classes: ClassVar[list[type[AllowAny]]] = [AllowAny]

    allowed_tour_types: ClassVar[set[str]] = {c[0] for c in Tour.TourType.choices}
    allowed_transports: ClassVar[set[str]] = {c[0] for c in Tour.TransportType.choices}

    def get_queryset(self) -> QuerySet[Tour]:
        qs = (
            Tour.objects.filter(is_active=True)
            .select_related("country")
            .prefetch_related("route_stops__city")
        )
        params = self.request.query_params

        city_query = params.get("city", "").strip()
        if city_query:
            qs = qs.filter(
                Q(route_stops__city__slug__iexact=city_query)
                | Q(route_stops__city__name__icontains=city_query)
                | Q(country__name__icontains=city_query)
            ).distinct()

        tour_type = params.get("tour_type", "").strip().lower()
        if tour_type:
            if tour_type not in self.allowed_tour_types:
                raise ValidationError({"tour_type": "Unsupported tour_type value."})
            qs = qs.filter(tour_type=tour_type)

        transport = params.get("transport", "").strip().lower()
        if transport:
            if transport not in self.allowed_transports:
                raise ValidationError({"transport": "Unsupported transport value."})
            qs = qs.filter(transport=transport)

        max_price_raw = params.get("max_price", "").strip()
        if max_price_raw:
            try:
                max_price = Decimal(max_price_raw)
                if not max_price.is_finite() or max_price <= 0 or max_price > Decimal("99999999.99"):
                    raise InvalidOperation
            except InvalidOperation as exc:
                raise ValidationError(
                    {"max_price": "Must be a positive decimal number."}
                ) from exc
            qs = qs.filter(price__lte=max_price)

        min_rating_raw = params.get("min_rating", "").strip()
        if min_rating_raw:
            try:
                min_rating = Decimal(min_rating_raw)
                if not (Decimal("1.00") <= min_rating <= Decimal("5.00")):
                    raise InvalidOperation
            except InvalidOperation as exc:
                raise ValidationError(
                    {"min_rating": "Must be between 1.0 and 5.0."}
                ) from exc
            qs = qs.filter(rating__gte=min_rating)

        guests_raw = params.get("guests", "").strip()
        if guests_raw:
            try:
                guests = int(guests_raw)
                if guests < 1:
                    raise ValueError
            except ValueError as exc:
                raise ValidationError(
                    {"guests": "Must be a positive integer."}
                ) from exc
            qs = qs.filter(max_guests__gte=guests)

        sort_key = params.get("sort", "newest").strip()
        order_by = ALLOWED_SORT_OPTIONS.get(sort_key, "-created_at")
        return qs.order_by(order_by)


class WishlistToggleAPIView(APIView):
    """Toggle a tour in the authenticated user's Wishlist."""

    permission_classes: ClassVar[list[type[IsAuthenticated]]] = [IsAuthenticated]

    def post(self, request: Request) -> Response:
        slug = str(request.data.get("tour_slug", "")).strip()
        if not slug:
            return Response(
                {"detail": "tour_slug is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        tour = get_object_or_404(Tour, slug=slug, is_active=True)
        existing = WishlistItem.objects.filter(user=request.user, tour=tour)
        if existing.exists():
            existing.delete()
            wishlisted = False
        else:
            WishlistItem.objects.create(user=request.user, tour=tour)
            wishlisted = True

        count = WishlistItem.objects.filter(user=request.user).count()
        return Response({"wishlisted": wishlisted, "count": count})
