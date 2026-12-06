"""Atomic booking checkout and IDOR-protected booking detail views."""

from datetime import date
from decimal import Decimal
from typing import Any

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.mail import EmailMessage
from django.core.validators import validate_email
from django.db import transaction
from django.db.models import F, Q, QuerySet
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views import View
from django.views.generic import DetailView

from accounts.email_utils import clean_email_subject
from accounts.models import GuideProfile, Notification, User
from bookings.models import Booking, BookingMessage
from bookings.pdf_voucher import generate_booking_voucher_pdf
from tours.models import Tour


class TourCheckoutView(LoginRequiredMixin, View):
    """Atomic checkout for ready-made tours using SELECT FOR UPDATE."""

    template_name = "bookings/checkout.html"

    def _get_tour(self, slug: str) -> Tour:
        return get_object_or_404(
            Tour.objects.filter(is_active=True).select_related("country"),
            slug=slug,
        )

    def get(self, request: HttpRequest, slug: str) -> HttpResponse:
        tour = self._get_tour(slug)
        guides = GuideProfile.objects.filter(
            is_suspended=False,
            user__is_active=True,
            countries=tour.country,
        ).select_related("user")
        return render(
            request,
            self.template_name,
            {
                "active_nav": "tours",
                "tour": tour,
                "guides": guides,
                "payment_methods": Booking.PaymentMethod.choices,
            },
        )

    def post(self, request: HttpRequest, slug: str) -> HttpResponse:
        try:
            start_date = date.fromisoformat(request.POST.get("start_date", ""))
            adults = int(request.POST.get("adults", "1"))
            children = int(request.POST.get("children", "0"))
        except (ValueError, TypeError):
            messages.error(request, "Please provide a valid date and guest count.")
            return redirect("bookings:checkout", slug=slug)

        total_guests = adults + children
        if adults < 1 or children < 0 or total_guests < 1:
            messages.error(request, "At least 1 adult traveler is required.")
            return redirect("bookings:checkout", slug=slug)

        traveler_name = request.POST.get("traveler_name", "").strip()
        traveler_email = request.POST.get("traveler_email", "").strip()
        traveler_phone = request.POST.get("traveler_phone", "").strip()
        payment_method = request.POST.get(
            "payment_method", Booking.PaymentMethod.CARD
        ).strip()
        if payment_method not in {c[0] for c in Booking.PaymentMethod.choices}:
            payment_method = Booking.PaymentMethod.CARD

        if not traveler_name or not traveler_email:
            messages.error(request, "Traveler name and email are required.")
            return redirect("bookings:checkout", slug=slug)

        guide: GuideProfile | None = None
        guide_slug = request.POST.get("guide_slug", "").strip()
        if guide_slug:
            guide = get_object_or_404(GuideProfile, slug=guide_slug)
            if guide.is_suspended:
                messages.error(request, "Selected guide is currently unavailable.")
                return redirect("bookings:checkout", slug=slug)

        with transaction.atomic():
            locked_tour = get_object_or_404(
                Tour.objects.select_for_update().filter(is_active=True),
                slug=slug,
            )
            if locked_tour.available_slots < total_guests:
                messages.error(
                    request,
                    f"Only {locked_tour.available_slots} slots remain for this tour.",
                )
                return redirect("bookings:checkout", slug=slug)

            locked_tour.available_slots = F("available_slots") - total_guests
            locked_tour.save(update_fields=["available_slots"])

            # Authoritative server-side price computed from locked DB row
            total_price = (locked_tour.price * Decimal(total_guests)).quantize(
                Decimal("0.01")
            )

            booking = Booking.objects.create(
                user=request.user,
                booking_type=Booking.BookingType.READY_TOUR,
                tour=locked_tour,
                guide=guide,
                start_date=start_date,
                adults=adults,
                children=children,
                total_guests=total_guests,
                traveler_name=traveler_name,
                traveler_email=traveler_email,
                traveler_phone=traveler_phone,
                payment_method=payment_method,
                payment_status=Booking.PaymentStatus.UNPAID,
                status=Booking.Status.PENDING,
                total_price=total_price,
            )

        messages.success(request, "Booking created! Proceed to payment.")
        return redirect("bookings:pay", public_id=booking.public_id)


class BookingPaymentView(LoginRequiredMixin, View):
    """IDOR-protected payment step (Card / PayPal / Bank Transfer)."""

    template_name = "bookings/pay.html"

    def _get_booking(self, request: HttpRequest, public_id: Any) -> Booking:
        qs = Booking.objects.select_related("tour__country", "guide__user")
        user = request.user
        if not (isinstance(user, User) and user.is_manager_or_admin):
            qs = qs.filter(user=user)
        return get_object_or_404(qs, public_id=public_id)

    def get(self, request: HttpRequest, public_id: Any) -> HttpResponse:
        booking = self._get_booking(request, public_id)
        if booking.payment_status == Booking.PaymentStatus.PAID:
            return redirect("bookings:complete", public_id=booking.public_id)
        return render(
            request,
            self.template_name,
            {"active_nav": "tours", "booking": booking},
        )

    def post(self, request: HttpRequest, public_id: Any) -> HttpResponse:
        with transaction.atomic():
            qs = Booking.objects.select_for_update()
            user = request.user
            if not (isinstance(user, User) and user.is_manager_or_admin):
                qs = qs.filter(user=user)
            booking = get_object_or_404(qs, public_id=public_id)
            if booking.payment_status != Booking.PaymentStatus.PAID:
                booking.payment_status = Booking.PaymentStatus.PAID
                booking.status = Booking.Status.CONFIRMED
                booking.save(update_fields=["payment_status", "status", "updated_at"])

                if booking.traveler_email:
                    validate_email(booking.traveler_email)
                    pdf_bytes = generate_booking_voucher_pdf(booking)
                    email = EmailMessage(
                        subject=clean_email_subject(
                            f"[Naviora Travel] Booking Confirmed â€” {booking.public_id}"
                        ),
                        body=(
                            f"Hello {booking.traveler_name},\n\n"
                            f"Your booking ({booking.public_id}) is confirmed!\n"
                            f"Total paid: ${booking.total_price}.\n\n"
                            "Your official PDF voucher is attached."
                        ),
                        to=[booking.traveler_email],
                    )
                    email.attach(
                        f"naviora-voucher-{str(booking.public_id)[:8]}.pdf",
                        pdf_bytes,
                        "application/pdf",
                    )
                    email.send(fail_silently=True)

        messages.success(request, "Payment confirmed! Your PDF voucher has been sent.")
        return redirect("bookings:complete", public_id=booking.public_id)


class BookingVoucherPDFView(LoginRequiredMixin, View):
    """IDOR-protected PDF voucher download endpoint."""

    def get(self, request: HttpRequest, public_id: Any) -> HttpResponse:
        qs = Booking.objects.select_related(
            "tour__country", "custom_tour__destination_city", "guide__user"
        )
        user = request.user
        if not (isinstance(user, User) and user.is_manager_or_admin):
            qs = qs.filter(user=user)
        booking = get_object_or_404(qs, public_id=public_id)

        pdf_bytes = generate_booking_voucher_pdf(booking)
        response = HttpResponse(pdf_bytes, content_type="application/pdf")
        response["Content-Disposition"] = (
            f'attachment; filename="naviora-voucher-{str(booking.public_id)[:8]}.pdf"'
        )
        return response


class BookingCompleteView(LoginRequiredMixin, DetailView):
    """IDOR-protected booking completion screen with reference public_id."""

    model = Booking
    template_name = "bookings/complete.html"
    context_object_name = "booking"
    slug_field = "public_id"
    slug_url_kwarg = "public_id"

    def get_queryset(self) -> QuerySet[Booking]:
        qs = Booking.objects.select_related("tour__country", "guide__user", "user")
        user = self.request.user
        if isinstance(user, User) and user.is_manager_or_admin:
            return qs
        return qs.filter(user=user)

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["active_nav"] = "tours"
        return context


class BookingGuideSelectView(LoginRequiredMixin, View):
    """Step 3 of Confirm & Pay: optionally pick a tour guide before Complete."""

    template_name = "bookings/guide_select.html"

    def _get_booking(self, request: HttpRequest, public_id: Any) -> Booking:
        qs = Booking.objects.select_related("tour__country", "guide__user")
        user = request.user
        if not (isinstance(user, User) and user.is_manager_or_admin):
            qs = qs.filter(user=user)
        return get_object_or_404(qs, public_id=public_id)

    def get(self, request: HttpRequest, public_id: Any) -> HttpResponse:
        booking = self._get_booking(request, public_id)
        guides = GuideProfile.objects.filter(is_suspended=False).select_related("user").order_by("-rating")[:10]
        return render(
            request,
            self.template_name,
            {"active_nav": "tours", "booking": booking, "guides": guides},
        )

    def post(self, request: HttpRequest, public_id: Any) -> HttpResponse:
        booking = self._get_booking(request, public_id)
        guide_id = request.POST.get("guide_id")
        if guide_id:
            guide = GuideProfile.objects.filter(pk=guide_id, is_suspended=False).first()
            if guide:
                booking.guide = guide
                booking.save(update_fields=["guide", "updated_at"])
        if isinstance(request.user, User):
            Notification.objects.create(
                user=request.user,
                title="Booking confirmed!",
                body=f"Your booking {str(booking.public_id)[:8]} is ready. Download your voucher or chat with your guide.",
                link=f"/bookings/{booking.public_id}/complete/",
            )
        return redirect("bookings:complete", public_id=booking.public_id)


class MessageCenterView(LoginRequiredMixin, View):
    """Booking chat Message Center (traveler <-> guide/support)."""

    template_name = "bookings/message_center.html"

    def get(self, request: HttpRequest) -> HttpResponse:
        user = request.user
        user_bookings = list(
            Booking.objects.filter(Q(user=user) | Q(guide__user=user))
            .select_related("tour", "guide__user", "user")
            .order_by("-created_at")
        )
        selected_id = request.GET.get("booking")
        active_booking: Booking | None = None
        if selected_id:
            for b in user_bookings:
                if str(b.public_id) == selected_id:
                    active_booking = b
                    break
        if active_booking is None and user_bookings:
            active_booking = user_bookings[0]

        chat_messages = (
            list(active_booking.messages.select_related("sender"))
            if active_booking
            else []
        )
        # Mark notifications as read when visiting Message Center
        Notification.objects.filter(user=user, is_read=False).update(is_read=True)

        return render(
            request,
            self.template_name,
            {
                "active_nav": "profile",
                "user_bookings": user_bookings,
                "active_booking": active_booking,
                "chat_messages": chat_messages,
            },
        )

    def post(self, request: HttpRequest) -> HttpResponse:
        user = request.user
        booking_id = request.POST.get("booking_id", "")
        body = request.POST.get("body", "").strip()
        booking = get_object_or_404(
            Booking.objects.filter(Q(user=user) | Q(guide__user=user)).select_related(
                "user", "guide__user", "tour"
            ),
            public_id=booking_id,
        )
        if body:
            BookingMessage.objects.create(
                booking=booking,
                sender=user,
                body=body[:2000],
            )
            # Notify the other party via bell Notification
            recipient: User | None = None
            if booking.guide and booking.guide.user_id != getattr(user, "id", None):
                recipient = booking.guide.user
            elif booking.user and booking.user_id != getattr(user, "id", None):
                recipient = booking.user
            if recipient is not None:
                Notification.objects.create(
                    user=recipient,
                    title=f"New message on {booking.tour.title if booking.tour else 'Booking'}",
                    body=body[:140],
                    link=f"/bookings/messages/?booking={booking.public_id}",
                )
        return redirect(f"/bookings/messages/?booking={booking.public_id}")


class BookingDetailView(LoginRequiredMixin, DetailView):
    """IDOR-protected booking confirmation view (owner or manager/admin only)."""

    model = Booking
    template_name = "bookings/booking_detail.html"
    context_object_name = "booking"
    slug_field = "public_id"
    slug_url_kwarg = "public_id"

    def get_queryset(self) -> QuerySet[Booking]:
        qs = Booking.objects.select_related("tour__country", "guide__user", "user")
        user = self.request.user
        if isinstance(user, User) and user.is_manager_or_admin:
            return qs
        return qs.filter(user=user)

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["active_nav"] = "tours"
        return context

