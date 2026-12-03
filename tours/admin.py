"""Django Admin configuration for tours, routes, gallery, reviews, and wishlist."""

from typing import ClassVar

from django.contrib import admin

from tours.models import Tour, TourCity, TourImage, TourReview, WishlistItem


class TourCityInline(admin.TabularInline):
    model = TourCity
    extra = 1
    ordering = ("order",)


class TourImageInline(admin.TabularInline):
    model = TourImage
    extra = 1
    ordering = ("order",)


@admin.register(Tour)
class TourAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "country",
        "price",
        "duration_days",
        "available_slots",
        "rating",
        "is_active",
    )
    list_filter = ("is_active", "tour_type", "transport", "country")
    search_fields = ("title", "slug", "country__name")
    readonly_fields = ("public_id", "created_at", "updated_at")
    inlines: ClassVar[list[type[admin.TabularInline]]] = [
        TourCityInline,
        TourImageInline,
    ]


@admin.register(TourReview)
class TourReviewAdmin(admin.ModelAdmin):
    list_display = ("tour", "user", "rating", "created_at")
    list_filter = ("rating",)
    search_fields = ("tour__title", "user__username")


@admin.register(WishlistItem)
class WishlistItemAdmin(admin.ModelAdmin):
    list_display = ("user", "tour", "created_at")
    search_fields = ("user__username", "tour__title")
