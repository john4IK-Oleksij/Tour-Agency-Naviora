"""Django Admin configuration for User and GuideProfile."""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from accounts.models import GuideInquiry, GuideProfile, User


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ("username", "email", "role", "is_subscribed", "is_active", "is_staff")
    list_filter = ("role", "is_subscribed", "is_active", "is_staff")
    search_fields = ("username", "email", "phone")
    fieldsets = (
        *UserAdmin.fieldsets,
        (
            "Naviora Profile",
            {"fields": ("role", "phone", "avatar", "is_subscribed", "tokens_valid_from")},
        ),
    )


@admin.register(GuideProfile)
class GuideProfileAdmin(admin.ModelAdmin):
    list_display = (
        "user",
        "slug",
        "experience_years",
        "daily_rate",
        "rating",
        "is_suspended",
    )
    list_filter = ("is_suspended", "experience_years")
    search_fields = ("user__username", "user__email", "slug", "contact_email")
    readonly_fields = ("public_id", "created_at", "updated_at")


@admin.register(GuideInquiry)
class GuideInquiryAdmin(admin.ModelAdmin):
    list_display = ("guide", "sender_name", "sender_email", "created_at")
    search_fields = ("guide__user__username", "sender_name", "sender_email", "message")
    readonly_fields = ("created_at",)
