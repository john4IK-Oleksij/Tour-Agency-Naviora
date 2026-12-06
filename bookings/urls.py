"""URL routes for bookings app."""

from django.urls import path

from bookings.views import (
    BookingCancelView,
    BookingCompleteView,
    BookingDetailView,
    BookingGuideSelectView,
    BookingPaymentView,
    BookingVoucherPDFView,
    MessageCenterView,
    TourCheckoutView,
    VoucherEmailRetryView,
)

app_name = "bookings"

urlpatterns = [
    path("messages/", MessageCenterView.as_view(), name="messages"),
    path("checkout/<slug:slug>/", TourCheckoutView.as_view(), name="checkout"),
    path("<uuid:public_id>/", BookingDetailView.as_view(), name="detail"),
    path("<uuid:public_id>/pay/", BookingPaymentView.as_view(), name="pay"),
    path("<uuid:public_id>/cancel/", BookingCancelView.as_view(), name="cancel"),
    path("<uuid:public_id>/guide/", BookingGuideSelectView.as_view(), name="guide_select"),
    path("<uuid:public_id>/complete/", BookingCompleteView.as_view(), name="complete"),
    path("<uuid:public_id>/email-retry/", VoucherEmailRetryView.as_view(), name="email_retry"),
    path(
        "<uuid:public_id>/voucher.pdf",
        BookingVoucherPDFView.as_view(),
        name="voucher_pdf",
    ),
]
