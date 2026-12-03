"""URL routes for tours app."""

from django.urls import path

from tours.views import TourDetailView, TourGalleryView, TourListView

app_name = "tours"

urlpatterns = [
    path("", TourListView.as_view(), name="list"),
    path("<slug:slug>/", TourDetailView.as_view(), name="detail"),
    path("<slug:slug>/gallery/", TourGalleryView.as_view(), name="gallery"),
]
