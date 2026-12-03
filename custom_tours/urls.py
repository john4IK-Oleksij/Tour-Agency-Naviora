"""URL routes for Custom Tour Builder."""

from django.urls import path

from custom_tours.views import CustomTourBuilderView, CustomTourSubmittedView

app_name = "custom_tours"

urlpatterns = [
    path("", CustomTourBuilderView.as_view(), name="builder"),
    path(
        "request/<uuid:public_id>/",
        CustomTourSubmittedView.as_view(),
        name="submitted",
    ),
]
