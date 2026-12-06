"""Public Tour Guide catalog, profile, inquiry, and Soft Lock moderation views."""

import logging
from typing import Any

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db.models import Q, QuerySet
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.views import View
from django.views.generic import DetailView, ListView

from accounts.email_utils import send_with_retry
from accounts.forms import GuideInquiryForm
from accounts.mixins import ManagerOrAdminRequiredMixin
from accounts.models import GuideProfile, Notification
from locations.models import City

security_logger = logging.getLogger("django.security")


class GuideListView(ListView):
    """Directory of active (non-suspended) tour guides."""

    model = GuideProfile
    template_name = "guides/guide_list.html"
    context_object_name = "guides"
    paginate_by = 8

    def get_queryset(self) -> QuerySet[GuideProfile]:
        qs = (
            GuideProfile.objects.filter(is_suspended=False, user__is_active=True)
            .select_related("user")
            .prefetch_related("cities__country", "tours")
            .order_by("-rating", "-experience_years")
        )
        city_slug = self.request.GET.get("city", "").strip()
        if city_slug:
            qs = qs.filter(cities__slug=city_slug).distinct()

        q = self.request.GET.get("q", "").strip()
        if q:
            qs = qs.filter(
                Q(user__username__icontains=q)
                | Q(user__first_name__icontains=q)
                | Q(user__last_name__icontains=q)
                | Q(bio__icontains=q)
            ).distinct()
        return qs

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["active_nav"] = "guides"
        context["cities"] = City.objects.select_related("country").order_by("name")
        context["selected_city"] = self.request.GET.get("city", "")
        context["search_query"] = self.request.GET.get("q", "")
        return context


class GuideDetailView(DetailView):
    """Public profile of an active tour guide by slug-shortuuid."""

    model = GuideProfile
    template_name = "guides/guide_detail.html"
    context_object_name = "guide"
    slug_field = "slug"
    slug_url_kwarg = "slug"

    def get_queryset(self) -> QuerySet[GuideProfile]:
        return (
            GuideProfile.objects.filter(is_suspended=False, user__is_active=True)
            .select_related("user")
            .prefetch_related("cities__country", "tours__country")
        )

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        guide: GuideProfile = self.object  # type: ignore[assignment]
        context["active_nav"] = "guides"
        context["guide_tours"] = guide.tours.filter(is_active=True).select_related(
            "country"
        )
        context["inquiry_form"] = GuideInquiryForm()
        return context


class GuideInquiryCreateView(View):
    """Handle traveler inquiry submission and notify the guide via email."""

    def post(self, request: HttpRequest, slug: str) -> HttpResponse:
        guide = get_object_or_404(
            GuideProfile.objects.select_related("user"),
            slug=slug,
            is_suspended=False,
            user__is_active=True,
        )
        form = GuideInquiryForm(request.POST)
        if form.is_valid():
            inquiry = form.save(commit=False)
            inquiry.guide = guide
            inquiry.save()

            Notification.objects.create(
                user=guide.user,
                title=f"New inquiry from {inquiry.sender_name}",
                body=inquiry.message[:140],
                link="/accounts/profile/",
            )

            recipient = guide.contact_email or guide.user.email
            if recipient:
                send_with_retry(
                    subject=f"[Naviora] New inquiry from {inquiry.sender_name}",
                    body=(
                        f"From: {inquiry.sender_name} <{inquiry.sender_email}>\n\n"
                        f"{inquiry.message}"
                    ),
                    recipient_list=[recipient],
                )
            messages.success(request, "Your message has been sent to the guide.")
        else:
            messages.error(request, "Please check the inquiry form fields.")
        return redirect("guides:detail", slug=guide.slug)


class GuideSuspendToggleView(ManagerOrAdminRequiredMixin, View):
    """Soft Lock moderation endpoint for Travel Managers and Admins."""

    def post(self, request: HttpRequest, slug: str) -> HttpResponse:
        guide = get_object_or_404(GuideProfile.objects.select_related("user"), slug=slug)
        if request.user == guide.user:
            security_logger.warning(
                "Self-moderation blocked: user=%s tried to toggle own suspension",
                request.user.pk,
            )
            raise PermissionDenied("You cannot modify your own suspension status.")

        guide.is_suspended = not guide.is_suspended
        reason = request.POST.get("reason", "").strip()
        guide.suspension_reason = reason if guide.is_suspended else ""
        guide.save(update_fields=["is_suspended", "suspension_reason", "updated_at"])

        action = "Suspended" if guide.is_suspended else "Unsuspended"
        security_logger.info(
            "%s guide=%s by moderator=%s reason=%s",
            action,
            guide.pk,
            request.user.pk,
            guide.suspension_reason,
        )
        messages.success(request, f"{action} guide {guide.user.username}.")
        return redirect("guides:list")
