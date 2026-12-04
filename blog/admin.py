"""Django Admin configuration for Blog Articles."""

from django.contrib import admin

from blog.models import Article


@admin.register(Article)
class ArticleAdmin(admin.ModelAdmin):
    list_display = ("title", "author", "is_published", "created_at")
    list_filter = ("is_published", "created_at")
    search_fields = ("title", "excerpt", "content")
    readonly_fields = ("public_id", "created_at", "updated_at")
