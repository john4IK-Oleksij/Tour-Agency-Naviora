"""Atomic booking checkout and IDOR-protected booking detail views."""

import uuid
from typing import Any

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core import signing
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import F, Q, QuerySet
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views import View
from django.views.generic import DetailView

from accounts.models import GuideProfile, Notification, User
from bookings.forms import TourCheckoutForm
from bookings.models import Booking, BookingMessage, VoucherEmail
from bookings.pdf_voucher import generate_booking_voucher_pdf
from bookings.pricing import BookingQuote, calculate_booking_quote
from bookings.services import (
    CONFIRMED_RESERVATION_DURATION,
    PENDING_RESERVATION_DURATION,
    expire_booking,
    expire_if_due,
    lock_booking_and_tour,
    release_reservation,
)
from bookings.voucher_email import MAX_MANUAL_RETRIES, RETRY_DELAY, recipient_allowed
from tours.models import Tour


class TourCheckoutView(LoginRequiredMixin, View):
    """Create a demo reservation using an acknowledged server-side quote."""

    template_name = "bookings/checkout.html"

    def _get_tour(self, slug: str) -> Tour:
        return get_object_or_404(
            Tour.objects.filter(is_active=True).select_related("country"),
            slug=slug,
        )

    def _render(
        self, request: HttpRequest, tour: Tour, form: TourCheckoutForm,
        quote: BookingQuote | None, *, status: int = 200
    ) -> HttpResponse:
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
                "form": form,
                "quote": quote,
            },
            status=status,
        )

    def _token(self, request: HttpRequest, tour: Tour, quote: BookingQuote) -> str:
        return signing.dumps(
            {"user": request.user.pk, "tour": tour.pk, "quote": quote.confirmation_data()},
            salt="bookings.checkout.quote",
        )

    def get(self, request: HttpRequest, slug: str) -> HttpResponse:
        tour = self._get_tour(slug)
        raw_guests = request.GET.get("guests", "1")
        promo_code = request.GET.get("promo_code", "")
        try:
            guests = int(raw_guests)
            quote = calculate_booking_quote(tour, guests, promo_code)
        except (ValueError, ValidationError) as exc:
            messages.error(request, str(exc))
            quote = None
        form = TourCheckoutForm(
            tour=tour,
            initial={
                "start_date": request.GET.get("start_date", ""),
                "adults": raw_guests,
                "children": 0,
                "traveler_name": request.user.get_full_name() or request.user.username,
                "traveler_email": request.user.email,
                "traveler_phone": request.user.phone,
                "promo_code": promo_code,
                "idempotency_key": uuid.uuid4(),
                "quote_token": self._token(request, tour, quote) if quote else "",
            },
        )
        return self._render(request, tour, form, quote)

    def post(self, request: HttpRequest, slug: str) -> HttpResponse:
        tour = self._get_tour(slug)
        form = TourCheckoutForm(request.POST, tour=tour)
        try:
            request_key = uuid.UUID(request.POST.get("idempotency_key", ""))
        except ValueError:
            request_key = None
        existing = Booking.objects.filter(idempotency_key=request_key).first() if request_key else None
        if existing:
            if existing.user_id == request.user.pk and existing.tour_id == tour.pk:
                return redirect("bookings:pay", public_id=existing.public_id)
            form.is_valid()
            form.add_error(None, "This checkout request cannot be reused.")
            return self._render(request, tour, form, None, status=400)
        if not form.is_valid():
            return self._render(request, tour, form, None, status=400)
        data = form.cleaned_data

        try:
            with transaction.atomic():
                locked_tour = get_object_or_404(
                    Tour.objects.select_for_update().filter(is_active=True), slug=slug
                )
                existing = Booking.objects.filter(
                    idempotency_key=data["idempotency_key"]
                ).first()
                if existing:
                    if existing.user_id == request.user.pk and existing.tour_id == tour.pk:
                        return redirect("bookings:pay", public_id=existing.public_id)
                    raise ValidationError("This checkout request cannot be reused.")
                total_guests = data["adults"] + data["children"]
                quote = calculate_booking_quote(
                    locked_tour, total_guests, data["promo_code"], lock_promo=True
                )
                try:
                    acknowledged = signing.loads(
                        data["quote_token"], salt="bookings.checkout.quote", max_age=3600
                    )
                except signing.BadSignature:
                    acknowledged = None
                if acknowledged != {
                    "user": request.user.pk,
                    "tour": tour.pk,
                    "quote": quote.confirmation_data(),
                }:
                    updated_data = form.data.copy()
                    updated_data["quote_token"] = self._token(request, locked_tour, quote)
                    form = TourCheckoutForm(updated_data, tour=locked_tour)
                    form.is_valid()
                    form.add_error(None, "Please review and confirm the current total.")
                    return self._render(request, locked_tour, form, quote, status=409)
                if locked_tour.available_slots < total_guests:
                    raise ValidationError(
                        f"Only {locked_tour.available_slots} slots remain for this tour."
                    )
                guide = None
                if data["guide_slug"]:
                    guide = GuideProfile.objects.select_for_update().filter(
                        slug=data["guide_slug"],
                        is_suspended=False,
                        user__is_active=True,
                        countries=locked_tour.country,
                    ).first()
                    if guide is None:
                        raise ValidationError("The selected guide is no longer available.")
                Tour.objects.filter(pk=locked_tour.pk).update(
                    available_slots=F("available_slots") - total_guests
                )
                booking = Booking.objects.create(
                    user=request.user,
                    booking_type=Booking.BookingType.READY_TOUR,
                    tour=locked_tour,
                    guide=guide,
                    start_date=data["start_date"],
                    adults=data["adults"],
                    children=data["children"],
                    total_guests=total_guests,
                    traveler_name=data["traveler_name"],
                    traveler_email=data["traveler_email"],
                    traveler_phone=data["traveler_phone"],
                    payment_status=Booking.PaymentStatus.UNPAID,
                    status=Booking.Status.PENDING,
                    total_price=quote.total,
                    unit_price_snapshot=quote.unit_price,
                    subtotal_snapshot=quote.subtotal,
                    promo_code_snapshot=quote.promo_code,
                    discount_percent_snapshot=quote.discount_percent,
                    discount_amount_snapshot=quote.discount_amount,
                    idempotency_key=data["idempotency_key"],
                    reservation_expires_at=timezone.now() + PENDING_RESERVATION_DURATION,
                    requires_legacy_review=False,
                )
        except ValidationError as exc:
            form.add_error(None, exc)
            return self._render(request, tour, form, None, status=400)
        except IntegrityError:
            existing = Booking.objects.filter(idempotency_key=data["idempotency_key"]).first()
            if existing and existing.user_id == request.user.pk and existing.tour_id == tour.pk:
                return redirect("bookings:pay", public_id=existing.public_id)
            if existing:
                form.add_error(None, "This checkout request cannot be reused.")
                return self._render(request, tour, form, None, status=400)
            raise

        messages.success(request, "Demo reservation created. No payment has been taken.")
        return redirect("bookings:pay", public_id=booking.public_id)


class BookingPaymentView(LoginRequiredMixin, View):
    """Confirm a demo reservation without collecting payment."""

    template_name = "bookings/pay.html"

    def _get_booking(self, request: HttpRequest, public_id: Any) -> Booking:
        qs = Booking.objects.select_related("tour__country", "guide__user")
        user = request.user
        if not (isinstance(user, User) and user.is_manager_or_admin):
            qs = qs.filter(user=user)
        return get_object_or_404(qs, public_id=public_id)

    def get(self, request: HttpRequest, public_id: Any) -> HttpResponse:
        booking = self._get_booking(request, public_id)
        expire_booking(booking.pk)
        booking.refresh_from_db()
        if booking.status in {Booking.Status.DEMO_CONFIRMED, Booking.Status.DEMO_COMPLETED}:
            return redirect("bookings:complete", public_id=booking.public_id)
        if booking.requires_legacy_review or booking.status != Booking.Status.PENDING:
            messages.error(request, "This reservation cannot be confirmed.")
            return redirect("bookings:detail", public_id=booking.public_id)
        return render(
            request,
            self.template_name,
            {"active_nav": "tours", "booking": booking},
        )

    def post(self, request: HttpRequest, public_id: Any) -> HttpResponse:
        owned_booking = self._get_booking(request, public_id)
        with transaction.atomic():
            booking, tour = lock_booking_and_tour(owned_booking.pk)
            if (
                not (isinstance(request.user, User) and request.user.is_manager_or_admin)
                and booking.user_id != request.user.pk
            ):
                raise Http404
            expire_if_due(booking, tour)
            if booking.requires_legacy_review:
                messages.error(request, "This older booking requires review.")
                return redirect("bookings:detail", public_id=booking.public_id)
            if booking.status == Booking.Status.DEMO_CONFIRMED:
                return redirect("bookings:complete", public_id=booking.public_id)
            if booking.status != Booking.Status.PENDING:
                messages.error(request, "This demo reservation can no longer be confirmed.")
                return redirect("bookings:detail", public_id=booking.public_id)
            booking.payment_status = Booking.PaymentStatus.SIMULATED
            booking.status = Booking.Status.DEMO_CONFIRMED
            booking.reservation_expires_at = timezone.now() + CONFIRMED_RESERVATION_DURATION
            booking.save(update_fields=[
                "payment_status", "status", "reservation_expires_at", "updated_at"
            ])
            VoucherEmail.objects.create(booking=booking, next_attempt_at=timezone.now())

        messages.success(request, "Demo confirmed. No payment was taken.")
        return redirect("bookings:complete", public_id=booking.public_id)


class BookingVoucherPDFView(LoginRequiredMixin, View):
    """Download a voucher only for an authorized, confirmed demo reservation."""

    def get(self, request: HttpRequest, public_id: Any) -> HttpResponse:
        qs = Booking.objects.all()
        user = request.user
        if not (isinstance(user, User) and user.is_manager_or_admin):
            qs = qs.filter(user=user)
        booking = get_object_or_404(qs, public_id=public_id)
        expire_booking(booking.pk)
        booking.refresh_from_db()
        if booking.requires_legacy_review or booking.status not in {
            Booking.Status.DEMO_CONFIRMED, Booking.Status.DEMO_COMPLETED
        }:
            raise Http404
        response = HttpResponse(generate_booking_voucher_pdf(booking), content_type="application/pdf")
        response["Content-Disposition"] = f'attachment; filename="demo-voucher-{booking.public_id}.pdf"'
        return response


class VoucherEmailRetryView(LoginRequiredMixin, View):
    def post(self, request: HttpRequest, public_id: Any) -> HttpResponse:
        booking = get_object_or_404(
            Booking, public_id=public_id, user=request.user, requires_legacy_review=False
        )
        with transaction.atomic():
            booking, tour = lock_booking_and_tour(booking.pk)
            if booking.user_id != request.user.pk:
                raise Http404
            expire_if_due(booking, tour)
            job = get_object_or_404(VoucherEmail.objects.select_for_update(), booking=booking)
            if (
                booking.status not in {Booking.Status.DEMO_CONFIRMED, Booking.Status.DEMO_COMPLETED}
                or job.status != VoucherEmail.Status.FAILED
                or job.manual_retries >= MAX_MANUAL_RETRIES
                or job.updated_at + RETRY_DELAY > timezone.now()
                or not recipient_allowed(booking.traveler_email)
            ):
                messages.error(request, "Email retry is unavailable or must be attempted later.")
            else:
                job.status = VoucherEmail.Status.PENDING
                job.attempts = 0
                job.manual_retries += 1
                job.next_attempt_at = timezone.now()
                job.last_error = ""
                job.save(update_fields=[
                    "status", "attempts", "manual_retries", "next_attempt_at", "last_error",
                    "updated_at",
                ])
                messages.success(request, "A new email attempt has been queued.")
        destination = (
            "bookings:complete"
            if booking.status in {Booking.Status.DEMO_CONFIRMED, Booking.Status.DEMO_COMPLETED}
            else "bookings:detail"
        )
        return redirect(destination, public_id=booking.public_id)


class BookingCancelView(LoginRequiredMixin, View):
    """Cancel an active demo reservation and release its places once."""

    def post(self, request: HttpRequest, public_id: Any) -> HttpResponse:
        qs = Booking.objects.all()
        if not (isinstance(request.user, User) and request.user.is_manager_or_admin):
            qs = qs.filter(user=request.user)
        owned_booking = get_object_or_404(qs, public_id=public_id)
        with transaction.atomic():
            booking, tour = lock_booking_and_tour(owned_booking.pk)
            if (
                not (isinstance(request.user, User) and request.user.is_manager_or_admin)
                and booking.user_id != request.user.pk
            ):
                raise Http404
            expire_if_due(booking, tour)
            if not booking.requires_legacy_review and booking.status in {
                Booking.Status.PENDING, Booking.Status.DEMO_CONFIRMED
            }:
                release_reservation(booking, tour, Booking.Status.CANCELED)
                messages.success(request, "Demo reservation canceled.")
            else:
                messages.error(request, "This reservation cannot be canceled.")
        return redirect("bookings:detail", public_id=booking.public_id)


class BookingCompleteView(LoginRequiredMixin, DetailView):
    """IDOR-protected booking completion screen with reference public_id."""

    model = Booking
    template_name = "bookings/complete.html"
    context_object_name = "booking"
    slug_field = "public_id"
    slug_url_kwarg = "public_id"

    def get_object(self, queryset: QuerySet[Booking] | None = None) -> Booking:
        booking = super().get_object(queryset)
        expire_booking(booking.pk)
        booking.refresh_from_db()
        if booking.status not in {Booking.Status.DEMO_CONFIRMED, Booking.Status.DEMO_COMPLETED}:
            raise Http404
        return booking

    def get_queryset(self) -> QuerySet[Booking]:
        qs = Booking.objects.filter(
            requires_legacy_review=False,
            status__in=[Booking.Status.DEMO_CONFIRMED, Booking.Status.DEMO_COMPLETED],
        ).select_related("tour__country", "guide__user", "user")
        user = self.request.user
        if isinstance(user, User) and user.is_manager_or_admin:
            return qs
        return qs.filter(user=user)

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["active_nav"] = "tours"
        context["voucher_email"] = VoucherEmail.objects.filter(booking=self.object).first()
        return context


class BookingGuideSelectView(LoginRequiredMixin, View):
    """Retire the old post-confirmation guide selection flow."""

    template_name = "bookings/guide_select.html"

    def _get_booking(self, request: HttpRequest, public_id: Any) -> Booking:
        qs = Booking.objects.select_related("tour__country", "guide__user")
        user = request.user
        if not (isinstance(user, User) and user.is_manager_or_admin):
            qs = qs.filter(user=user)
        return get_object_or_404(qs, public_id=public_id)

    def get(self, request: HttpRequest, public_id: Any) -> HttpResponse:
        booking = self._get_booking(request, public_id)
        messages.info(request, "The guide is selected when creating the demo reservation.")
        return redirect("bookings:detail", public_id=booking.public_id)

    def post(self, request: HttpRequest, public_id: Any) -> HttpResponse:
        return self.get(request, public_id)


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

    def get_object(self, queryset: QuerySet[Booking] | None = None) -> Booking:
        booking = super().get_object(queryset)
        expire_booking(booking.pk)
        booking.refresh_from_db()
        return booking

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

