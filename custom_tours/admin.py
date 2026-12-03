"""Django Admin configuration for CustomTourRequest."""

from django.contrib import admin

from custom_tours.models import CustomTourRequest


@admin.register(CustomTourRequest)
class CustomTourRequestAdmin(admin.ModelAdmin):
    list_display = (
        "public_id",
        "destination_city",
        "start_date",
        "end_date",
        "adults",
        "estimated_price",
        "status",
        "created_at",
    )
    list_filter = ("status", "transport", "destination_city__country")
    search_fields = ("public_id", "destination_city__name", "user__username")
    readonly_fields = ("public_id", "estimated_price", "created_at", "updated_at")
