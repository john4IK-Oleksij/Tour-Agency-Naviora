"""Django Admin configuration for geographical directory."""

from typing import ClassVar

from django.contrib import admin

from locations.models import City, Continent, Country


@admin.register(Continent)
class ContinentAdmin(admin.ModelAdmin):
    list_display = ("name", "slug")
    search_fields = ("name", "slug")
    prepopulated_fields: ClassVar[dict[str, tuple[str, ...]]] = {"slug": ("name",)}


@admin.register(Country)
class CountryAdmin(admin.ModelAdmin):
    list_display = ("name", "continent", "code", "slug")
    list_filter = ("continent",)
    search_fields = ("name", "code", "slug")
    prepopulated_fields: ClassVar[dict[str, tuple[str, ...]]] = {"slug": ("name",)}


@admin.register(City)
class CityAdmin(admin.ModelAdmin):
    list_display = ("name", "country", "price_per_night", "rating", "slug")
    list_filter = ("country__continent", "country")
    search_fields = ("name", "country__name", "slug")
    prepopulated_fields: ClassVar[dict[str, tuple[str, ...]]] = {"slug": ("name",)}
