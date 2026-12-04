"""URL routes for blog app."""

from django.urls import path

from blog.views import BlogDetailView, BlogListView

app_name = "blog"

urlpatterns = [
    path("", BlogListView.as_view(), name="list"),
    path("<slug:slug>/", BlogDetailView.as_view(), name="detail"),
]
