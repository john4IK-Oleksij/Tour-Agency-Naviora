"""Django Admin configuration for Blog Articles."""

from django.contrib import admin

from blog.models import Article, ContactInquiry, NewsletterSubscriber


@admin.register(Article)
class ArticleAdmin(admin.ModelAdmin):
    list_display = ("title", "author", "is_published", "created_at")
    list_filter = ("is_published", "created_at")
    search_fields = ("title", "excerpt", "content")
    readonly_fields = ("public_id", "created_at", "updated_at")


@admin.register(NewsletterSubscriber)
class NewsletterSubscriberAdmin(admin.ModelAdmin):
    list_display = ("email", "is_active", "created_at")
    list_filter = ("is_active", "created_at")
    search_fields = ("email",)
    readonly_fields = ("created_at",)


@admin.register(ContactInquiry)
class ContactInquiryAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "email", "created_at")
    readonly_fields = ("name", "email", "message", "created_at")

    def has_add_permission(self, request):
        return False
