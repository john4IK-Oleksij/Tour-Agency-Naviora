"""URL routes for bookings app."""

from django.urls import path

from bookings.views import BookingDetailView, TourCheckoutView

app_name = "bookings"

urlpatterns = [
    path("checkout/<slug:slug>/", TourCheckoutView.as_view(), name="checkout"),
    path("<uuid:public_id>/", BookingDetailView.as_view(), name="detail"),
]
