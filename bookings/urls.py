"""URL routes for bookings app."""

from django.urls import path

from bookings.views import (
    BookingCompleteView,
    BookingDetailView,
    BookingPaymentView,
    BookingVoucherPDFView,
    TourCheckoutView,
)

app_name = "bookings"

urlpatterns = [
    path("checkout/<slug:slug>/", TourCheckoutView.as_view(), name="checkout"),
    path("<uuid:public_id>/", BookingDetailView.as_view(), name="detail"),
    path("<uuid:public_id>/pay/", BookingPaymentView.as_view(), name="pay"),
    path("<uuid:public_id>/complete/", BookingCompleteView.as_view(), name="complete"),
    path(
        "<uuid:public_id>/voucher.pdf",
        BookingVoucherPDFView.as_view(),
        name="voucher_pdf",
    ),
]
