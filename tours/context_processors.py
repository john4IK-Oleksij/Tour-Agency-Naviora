"""Template context processors for header indicators and shared sections."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from accounts.models import Notification
from tours.models import Tour, WishlistItem

if TYPE_CHECKING:
    from django.http import HttpRequest


def wishlist_context(request: HttpRequest) -> dict[str, Any]:
    """Provide wishlist count, unread notifications, and Discover More tours."""
    if request.user.is_authenticated:
        wishlisted_tour_ids = set(
            WishlistItem.objects.filter(user=request.user).values_list("tour_id", flat=True)
        )
        wishlist_count = len(wishlisted_tour_ids)
        unread_qs = Notification.objects.filter(user=request.user, is_read=False)
        unread_notifications_count = unread_qs.count()
        recent_notifications = list(
            Notification.objects.filter(user=request.user)[:5]
        )
    else:
        wishlisted_tour_ids = set()
        wishlist_count = 0
        unread_notifications_count = 0
        recent_notifications = []

    discover_tours = list(
        Tour.objects.filter(is_active=True)
        .select_related("country")
        .order_by("-rating", "price")[:4]
    )

    return {
        "wishlist_count": wishlist_count,
        "wishlisted_tour_ids": wishlisted_tour_ids,
        "unread_notifications_count": unread_notifications_count,
        "recent_notifications": recent_notifications,
        "discover_tours": discover_tours,
    }
