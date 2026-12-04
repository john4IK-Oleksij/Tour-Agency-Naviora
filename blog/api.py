"""DRF API endpoint for newsletter subscriptions."""

from typing import ClassVar

from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from blog.models import NewsletterSubscriber


class NewsletterSubscribeAPIView(APIView):
    """Subscribe an email address to the Naviora Travel newsletter."""

    permission_classes: ClassVar[list[type]] = [AllowAny]

    def post(self, request: Request) -> Response:
        raw_email = str(request.data.get("email", "")).strip().lower()
        try:
            validate_email(raw_email)
        except ValidationError:
            return Response(
                {"detail": "Please enter a valid email address."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        subscriber, created = NewsletterSubscriber.objects.get_or_create(
            email=raw_email,
            defaults={"is_active": True},
        )
        if not created and not subscriber.is_active:
            subscriber.is_active = True
            subscriber.save(update_fields=["is_active"])

        return Response(
            {
                "subscribed": True,
                "created": created,
                "message": (
                    "Thank you for subscribing!"
                    if created
                    else "You are already subscribed."
                ),
            },
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )
