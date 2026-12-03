"""URL routes for tours app."""

from django.urls import path

from tours.views import TourListView

app_name = "tours"

urlpatterns = [
    path("", TourListView.as_view(), name="list"),
]
