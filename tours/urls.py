"""URL routes for tours app."""

from django.urls import path

from tours.views import (
    TourDetailView,
    TourGalleryView,
    TourListView,
    TourReviewCreateView,
    WishlistListView,
)

app_name = "tours"

urlpatterns = [
    path("", TourListView.as_view(), name="list"),
    path("wishlist/", WishlistListView.as_view(), name="wishlist"),
    path("<slug:slug>/", TourDetailView.as_view(), name="detail"),
    path("<slug:slug>/gallery/", TourGalleryView.as_view(), name="gallery"),
    path("<slug:slug>/review/", TourReviewCreateView.as_view(), name="review"),
]
