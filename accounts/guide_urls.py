"""URL routes for public tour guides directory and profiles."""

from django.urls import path

from accounts.guide_views import GuideDetailView, GuideListView

app_name = "guides"

urlpatterns = [
    path("", GuideListView.as_view(), name="list"),
    path("<slug:slug>/", GuideDetailView.as_view(), name="detail"),
]
