"""DRF API endpoint for validating promo codes."""

from typing import ClassVar

from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from bookings.models import PromoCode


class PromoValidateAPIView(APIView):
    """Validate an active promo code and return its discount percentage."""

    permission_classes: ClassVar[list[type]] = [AllowAny]

    def get(self, request: Request) -> Response:
        code = str(request.query_params.get("code", "")).strip().upper()
        if not code:
            return Response(
                {"valid": False, "discount_percent": 0},
                status=status.HTTP_200_OK,
            )
        promo = PromoCode.objects.filter(code__iexact=code, is_active=True).first()
        if not promo:
            return Response(
                {"valid": False, "discount_percent": 0, "detail": "Invalid promo code."},
                status=status.HTTP_200_OK,
            )
        return Response(
            {
                "valid": True,
                "code": promo.code,
                "discount_percent": promo.discount_percent,
            },
            status=status.HTTP_200_OK,
        )
