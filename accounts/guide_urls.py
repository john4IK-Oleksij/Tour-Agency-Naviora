"""URL routes for public tour guides directory, profiles, inquiries, and moderation."""

from django.urls import path

from accounts.guide_views import (
    GuideDetailView,
    GuideInquiryCreateView,
    GuideListView,
    GuideSuspendToggleView,
)

app_name = "guides"

urlpatterns = [
    path("", GuideListView.as_view(), name="list"),
    path("<slug:slug>/", GuideDetailView.as_view(), name="detail"),
    path("<slug:slug>/inquire/", GuideInquiryCreateView.as_view(), name="inquire"),
    path(
        "<slug:slug>/toggle-suspend/",
        GuideSuspendToggleView.as_view(),
        name="toggle_suspend",
    ),
]
