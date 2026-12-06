"""Atomic checkout, race-condition slot protection, and IDOR tests for Iteration 13."""

from base64 import a85decode
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal
from io import StringIO
from smtplib import SMTPAuthenticationError, SMTPServerDisconnected
from threading import Barrier
from typing import ClassVar
from unittest.mock import patch
from zlib import decompress
from zlib import error as ZlibError

from django.core import mail
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import IntegrityError, close_old_connections, connection, transaction
from django.db.migrations.executor import MigrationExecutor
from django.test import (
    Client,
    TestCase,
    TransactionTestCase,
    override_settings,
    skipUnlessDBFeature,
)
from django.utils import timezone

from accounts.models import GuideProfile, User
from bookings.models import Booking, PromoCode, VoucherEmail, VoucherEmailRateLimit
from bookings.pricing import calculate_booking_quote
from bookings.voucher_email import (
    CLAIM_TIMEOUT,
    MAX_MANUAL_RETRIES,
    MAX_RECIPIENT_ATTEMPTS,
    RETRY_DELAY,
    process_voucher_email,
)
from locations.models import Continent, Country
from tours.models import Tour


class AtomicBookingSecurityTests(TestCase):
    """Verify demo checkout, state transitions and ownership."""

    def setUp(self) -> None:
        self.password = "StrongPassword!2026"
        self.user_a = User.objects.create_user(
            username="buyer_a",
            email="buyer_a@example.com",
            password=self.password,
        )
        self.user_b = User.objects.create_user(
            username="buyer_b",
            email="buyer_b@example.com",
            password=self.password,
        )
        self.continent = Continent.objects.create(name="Europe")
        self.country = Country.objects.create(continent=self.continent, name="Spain")
        self.tour = Tour.objects.create(
            title="Barcelona Highlights",
            description="Gaudi & tapas.",
            country=self.country,
            price=Decimal("400.00"),
            duration_days=3,
            duration_nights=2,
            max_guests=5,
            available_slots=3,
            is_active=True,
        )

    def checkout_data(self, guests: int = 1, promo_code: str = "") -> dict[str, str]:
        response = self.client.get(
            f"/bookings/checkout/{self.tour.slug}/",
            {"guests": guests, "promo_code": promo_code},
        )
        initial = response.context["form"].initial
        return {
            "start_date": str(timezone.localdate() + timedelta(days=30)),
            "adults": str(guests),
            "children": "0",
            "traveler_name": "Buyer A",
            "traveler_email": "buyer_a@example.com",
            "promo_code": promo_code,
            "idempotency_key": str(initial["idempotency_key"]),
            "quote_token": initial["quote_token"],
        }

    def test_checkout_is_idempotent_and_ignores_forged_price(self) -> None:
        self.client.force_login(self.user_a)
        data = self.checkout_data(guests=2)
        data["total_price"] = "1.00"
        resp = self.client.post(f"/bookings/checkout/{self.tour.slug}/", data)
        self.assertEqual(resp.status_code, 302)
        self.tour.refresh_from_db()
        self.assertEqual(self.tour.available_slots, 1)
        booking = Booking.objects.get()
        self.assertEqual(booking.total_price, Decimal("800.00"))
        self.assertFalse(booking.requires_legacy_review)
        self.assertEqual(booking.subtotal_snapshot, Decimal("800.00"))
        repeated = self.client.post(f"/bookings/checkout/{self.tour.slug}/", data)
        self.assertEqual(repeated.url, resp.url)
        self.tour.refresh_from_db()
        self.assertEqual(self.tour.available_slots, 1)
        self.assertEqual(Booking.objects.count(), 1)
        self.client.force_login(self.user_b)
        self.assertEqual(self.client.get(f"/bookings/{booking.public_id}/").status_code, 404)

    def test_checkout_validates_contact_date_capacity_and_guide(self) -> None:
        self.client.force_login(self.user_a)
        data = self.checkout_data()
        for field, value in (
            ("start_date", str(timezone.localdate() - timedelta(days=1))),
            ("traveler_email", "invalid"),
            ("adults", "6"),
        ):
            with self.subTest(field=field):
                invalid = {**data, field: value}
                self.assertEqual(
                    self.client.post(f"/bookings/checkout/{self.tour.slug}/", invalid).status_code,
                    400,
                )
        guide_user = User.objects.create_user(
            username="susp_g",
            email="susp_g@example.com",
            password=self.password,
            role=User.Role.GUIDE,
        )
        susp_guide = GuideProfile.objects.create(user=guide_user, is_suspended=True)
        response = self.client.post(
            f"/bookings/checkout/{self.tour.slug}/",
            {**data, "guide_slug": susp_guide.slug},
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Booking.objects.count(), 0)

    def test_simulation_is_idempotent_and_cannot_confirm_canceled_booking(self) -> None:
        self.client.force_login(self.user_a)
        self.client.post(f"/bookings/checkout/{self.tour.slug}/", self.checkout_data())
        booking = Booking.objects.get()
        self.client.force_login(self.user_b)
        self.assertEqual(self.client.post(f"/bookings/{booking.public_id}/pay/").status_code, 404)
        self.assertEqual(self.client.post(f"/bookings/{booking.public_id}/cancel/").status_code, 404)
        self.client.force_login(self.user_a)
        pay = f"/bookings/{booking.public_id}/pay/"
        self.assertEqual(self.client.post(pay).status_code, 302)
        booking.refresh_from_db()
        self.assertEqual(booking.payment_status, Booking.PaymentStatus.SIMULATED)
        self.assertEqual(booking.status, Booking.Status.DEMO_CONFIRMED)
        expires_at = booking.reservation_expires_at
        self.assertEqual(self.client.post(pay).status_code, 302)
        booking.refresh_from_db()
        self.assertEqual(booking.reservation_expires_at, expires_at)
        self.client.post(f"/bookings/{booking.public_id}/cancel/")
        self.client.post(f"/bookings/{booking.public_id}/cancel/")
        self.client.post(pay)
        booking.refresh_from_db()
        self.tour.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.CANCELED)
        self.assertEqual(self.tour.available_slots, 3)

    def test_promo_quote_rounding_and_changed_price_confirmation(self) -> None:
        self.tour.price = Decimal("10.05")
        self.tour.save(update_fields=["price"])
        PromoCode.objects.create(code="SAVE", discount_percent=10)
        quote = calculate_booking_quote(self.tour, 1, "save")
        self.assertEqual(quote.discount_amount, Decimal("1.01"))
        self.assertEqual(quote.total, Decimal("9.04"))
        self.client.force_login(self.user_a)
        data = self.checkout_data(promo_code="save")
        self.tour.price = Decimal("20.00")
        self.tour.save(update_fields=["price"])
        response = self.client.post(f"/bookings/checkout/{self.tour.slug}/", data)
        self.assertEqual(response.status_code, 409)
        self.assertEqual(Booking.objects.count(), 0)
        updated = response.context["form"].data
        response = self.client.post(f"/bookings/checkout/{self.tour.slug}/", updated)
        self.assertEqual(response.status_code, 302)
        booking = Booking.objects.get()
        self.assertEqual(booking.total_price, Decimal("18.00"))
        self.assertEqual(booking.discount_amount_snapshot, Decimal("2.00"))

    def test_promo_snapshot_and_overbooking(self) -> None:
        self.tour.price = Decimal("125.50")
        self.tour.save(update_fields=["price"])
        PromoCode.objects.create(code="SAVE", discount_percent=10)
        self.client.force_login(self.user_a)
        data = self.checkout_data(guests=3, promo_code="save")
        self.client.post(f"/bookings/checkout/{self.tour.slug}/", data)
        booking = Booking.objects.get()
        self.assertEqual(booking.subtotal_snapshot, Decimal("376.50"))
        self.assertEqual(booking.discount_amount_snapshot, Decimal("37.65"))
        self.assertEqual(booking.total_price, Decimal("338.85"))
        extra = self.checkout_data()
        self.assertEqual(
            self.client.post(f"/bookings/checkout/{self.tour.slug}/", extra).status_code, 400
        )
        self.assertEqual(Booking.objects.count(), 1)

    def test_invalid_promo_and_zero_total_are_rejected(self) -> None:
        self.client.force_login(self.user_a)
        inactive = PromoCode.objects.create(code="OFF", discount_percent=10, is_active=False)
        for code in ("MISSING", inactive.code):
            with self.subTest(code=code):
                data = self.checkout_data()
                data["promo_code"] = code
                response = self.client.post(f"/bookings/checkout/{self.tour.slug}/", data)
                self.assertEqual(response.status_code, 400)
                self.assertContains(response, "invalid or inactive", status_code=400)
        self.tour.price = Decimal("0.01")
        PromoCode.objects.create(code="NEARFREE", discount_percent=99)
        with self.assertRaises(ValidationError):
            calculate_booking_quote(self.tour, 1, "NEARFREE")
        self.assertEqual(Booking.objects.count(), 0)

    def test_changed_discount_requires_new_confirmation(self) -> None:
        promo = PromoCode.objects.create(code="SAVE", discount_percent=10)
        self.client.force_login(self.user_a)
        data = self.checkout_data(promo_code="SAVE")
        promo.discount_percent = 20
        promo.save(update_fields=["discount_percent"])
        response = self.client.post(f"/bookings/checkout/{self.tour.slug}/", data)
        self.assertEqual(response.status_code, 409)
        self.assertEqual(Booking.objects.count(), 0)
        response = self.client.post(
            f"/bookings/checkout/{self.tour.slug}/", response.context["form"].data
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Booking.objects.get().total_price, Decimal("320.00"))

    def test_database_failure_rolls_back_reserved_places(self) -> None:
        self.client.force_login(self.user_a)
        data = self.checkout_data()
        with (
            patch("bookings.views.Booking.objects.create", side_effect=IntegrityError("test")),
            self.assertRaises(IntegrityError),
        ):
            self.client.post(f"/bookings/checkout/{self.tour.slug}/", data)
        self.tour.refresh_from_db()
        self.assertEqual(self.tour.available_slots, 3)
        self.assertEqual(Booking.objects.count(), 0)

    def test_expired_reservations_release_only_once(self) -> None:
        self.client.force_login(self.user_a)
        self.client.post(f"/bookings/checkout/{self.tour.slug}/", self.checkout_data())
        booking = Booking.objects.get()
        booking.reservation_expires_at = timezone.now() - timedelta(seconds=1)
        booking.save(update_fields=["reservation_expires_at"])
        call_command("expire_demo_reservations", stdout=StringIO())
        call_command("expire_demo_reservations", stdout=StringIO())
        self.client.post(f"/bookings/{booking.public_id}/pay/")
        booking.refresh_from_db()
        self.tour.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.EXPIRED)
        self.assertEqual(self.tour.available_slots, 3)

    def test_confirmed_reservation_expires_without_losing_simulated_status(self) -> None:
        self.client.force_login(self.user_a)
        self.client.post(f"/bookings/checkout/{self.tour.slug}/", self.checkout_data())
        booking = Booking.objects.get()
        self.client.post(f"/bookings/{booking.public_id}/pay/")
        Booking.objects.filter(pk=booking.pk).update(
            reservation_expires_at=timezone.now() - timedelta(seconds=1)
        )
        response = self.client.get(f"/bookings/{booking.public_id}/complete/")
        self.assertEqual(response.status_code, 200)
        booking.refresh_from_db()
        self.tour.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.DEMO_COMPLETED)
        self.assertEqual(booking.payment_status, Booking.PaymentStatus.SIMULATED)
        self.assertEqual(self.tour.available_slots, 3)
        self.assertContains(response, "Demo reservation completed")
        self.assertContains(response, "places have been released")
        self.assertEqual(
            self.client.get(f"/bookings/{booking.public_id}/voucher.pdf").status_code, 200
        )

    def test_detail_expires_pending_reservation_and_legacy_cannot_be_confirmed(self) -> None:
        self.client.force_login(self.user_a)
        self.client.post(f"/bookings/checkout/{self.tour.slug}/", self.checkout_data())
        booking = Booking.objects.get()
        self.assertEqual(self.client.get(f"/bookings/{booking.public_id}/complete/").status_code, 404)
        booking.reservation_expires_at = timezone.now() - timedelta(seconds=1)
        booking.save(update_fields=["reservation_expires_at"])
        response = self.client.get(f"/bookings/{booking.public_id}/")
        self.assertContains(response, "Expired")
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.EXPIRED)
        booking.status = Booking.Status.PENDING
        booking.requires_legacy_review = True
        booking.save(update_fields=["status", "requires_legacy_review"])
        self.client.post(f"/bookings/{booking.public_id}/pay/")
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.PENDING)
        self.assertEqual(self.client.get(f"/bookings/{booking.public_id}/complete/").status_code, 404)

    def test_voucher_is_restricted_and_contains_demo_snapshot(self) -> None:
        self.tour.price = Decimal("125.50")
        self.tour.save(update_fields=["price"])
        PromoCode.objects.create(code="SAVE", discount_percent=10)
        self.client.force_login(self.user_a)
        data = self.checkout_data(guests=3, promo_code="save")
        data["traveler_name"] = "Київ & тест"
        self.client.post(
            f"/bookings/checkout/{self.tour.slug}/",
            data,
        )
        booking = Booking.objects.get()
        url = f"/bookings/{booking.public_id}/voucher.pdf"
        self.assertEqual(self.client.get(url).status_code, 404)
        self.client.post(f"/bookings/{booking.public_id}/pay/")
        self.client.force_login(self.user_b)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.client.force_login(self.user_a)
        from reportlab.platypus import Table

        with patch("bookings.pdf_voucher.Table", wraps=Table) as table:
            response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertTrue(response.content.startswith(b"%PDF-"))
        decoded_streams = []
        for chunk in response.content.split(b"\nstream\n")[1:]:
            stream = chunk.split(b"endstream", 1)[0]
            try:
                decoded_streams.append(
                    decompress(a85decode(stream.strip().removesuffix(b"~>")))
                )
            except (ValueError, ZlibError):
                decoded_streams.append(decompress(stream))
        self.assertTrue(any(
            b"DEMO - NOT VALID FOR TRAVEL" in stream and b"338.85" in stream
            for stream in decoded_streams
        ))
        rows = [[label, value.getPlainText()] for label, value in table.call_args.args[0]]
        self.assertIn(["Payment", "Simulated - no payment taken"], rows)
        self.assertIn(["Demo total", "$338.85"], rows)
        self.assertIn(["Subtotal", "$376.50"], rows)
        self.assertIn(["Discount", "10% / $37.65"], rows)
        self.assertIn(["Traveler Name", "Київ & тест"], rows)
        self.assertTrue(any(b"041A" in stream and b"0457" in stream for stream in decoded_streams))
        self.client.post(f"/bookings/{booking.public_id}/cancel/")
        self.assertEqual(self.client.get(url).status_code, 404)

    @override_settings(
        EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
        DEMO_VOUCHER_EMAIL_ENABLED=True,
        DEMO_VOUCHER_EMAIL_ALLOWLIST=["buyer_a@example.com"],
    )
    def test_voucher_email_is_queued_once_and_accepted_with_attachment(self) -> None:
        self.tour.price = Decimal("125.50")
        self.tour.save(update_fields=["price"])
        PromoCode.objects.create(code="SAVE", discount_percent=10)
        self.client.force_login(self.user_a)
        self.client.post(
            f"/bookings/checkout/{self.tour.slug}/",
            self.checkout_data(guests=3, promo_code="save"),
        )
        booking = Booking.objects.get()
        self.client.post(f"/bookings/{booking.public_id}/pay/")
        self.client.post(f"/bookings/{booking.public_id}/pay/")
        self.assertEqual(VoucherEmail.objects.count(), 1)
        call_command("process_voucher_emails", stdout=StringIO())
        call_command("process_voucher_emails", stdout=StringIO())
        job = VoucherEmail.objects.get()
        self.assertEqual(job.status, VoucherEmail.Status.ACCEPTED)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("DEMO", mail.outbox[0].subject)
        self.assertIn("No payment", mail.outbox[0].body)
        self.assertIn("Subtotal: $376.50", mail.outbox[0].body)
        self.assertIn("Discount: 10% ($37.65)", mail.outbox[0].body)
        self.assertIn("Demo total: $338.85", mail.outbox[0].body)
        self.assertEqual(mail.outbox[0].attachments[0].mimetype, "application/pdf")

    @override_settings(
        EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
        DEMO_VOUCHER_EMAIL_ENABLED=True,
        DEMO_VOUCHER_EMAIL_ALLOWLIST=["buyer_a@example.com"],
    )
    def test_email_failures_stale_claim_and_manual_retry_are_bounded(self) -> None:
        self.client.force_login(self.user_a)
        self.client.post(f"/bookings/checkout/{self.tour.slug}/", self.checkout_data())
        booking = Booking.objects.get()
        self.client.post(f"/bookings/{booking.public_id}/pay/")
        job = VoucherEmail.objects.get()
        with patch("bookings.voucher_email.EmailMessage.send", side_effect=SMTPServerDisconnected):
            for attempt in range(1, 4):
                call_command("process_voucher_emails", stdout=StringIO())
                job.refresh_from_db()
                self.assertEqual(job.attempts, attempt)
                self.assertEqual(
                    job.status, VoucherEmail.Status.FAILED if attempt == 3 else VoucherEmail.Status.PENDING
                )
                VoucherEmail.objects.filter(pk=job.pk).update(next_attempt_at=timezone.now())
        VoucherEmail.objects.filter(pk=job.pk).update(
            updated_at=timezone.now() - RETRY_DELAY - timedelta(seconds=1)
        )
        self.client.post(f"/bookings/{booking.public_id}/email-retry/")
        job.refresh_from_db()
        self.assertEqual(job.manual_retries, 1)
        self.assertEqual(job.status, VoucherEmail.Status.PENDING)
        VoucherEmail.objects.filter(pk=job.pk).update(
            status=VoucherEmail.Status.SENDING,
            claimed_at=timezone.now() - CLAIM_TIMEOUT - timedelta(seconds=1),
        )
        with patch(
            "bookings.voucher_email.EmailMessage.send",
            side_effect=SMTPAuthenticationError(535, b"secret"),
        ):
            call_command("process_voucher_emails", stdout=StringIO())
        job.refresh_from_db()
        self.assertEqual(job.status, VoucherEmail.Status.FAILED)
        self.assertEqual(job.last_error, "smtp_authentication")
        VoucherEmail.objects.filter(pk=job.pk).update(
            manual_retries=MAX_MANUAL_RETRIES, updated_at=timezone.now() - RETRY_DELAY
        )
        self.client.post(f"/bookings/{booking.public_id}/email-retry/")
        job.refresh_from_db()
        self.assertEqual(job.status, VoucherEmail.Status.FAILED)

    @override_settings(
        EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
        DEMO_VOUCHER_EMAIL_ENABLED=True,
        DEMO_VOUCHER_EMAIL_ALLOWLIST=[],
    )
    def test_non_allowlisted_email_is_not_sent(self) -> None:
        self.client.force_login(self.user_a)
        self.client.post(f"/bookings/checkout/{self.tour.slug}/", self.checkout_data())
        booking = Booking.objects.get()
        self.client.post(f"/bookings/{booking.public_id}/pay/")
        call_command("process_voucher_emails", stdout=StringIO())
        self.assertEqual(VoucherEmail.objects.get().status, VoucherEmail.Status.FAILED)
        self.assertEqual(len(mail.outbox), 0)

    def test_confirmation_and_outbox_are_atomic(self) -> None:
        self.client.force_login(self.user_a)
        self.client.post(f"/bookings/checkout/{self.tour.slug}/", self.checkout_data())
        booking = Booking.objects.get()
        with (
            patch("bookings.views.VoucherEmail.objects.create", side_effect=IntegrityError("test")),
            self.assertRaises(IntegrityError),
        ):
            self.client.post(f"/bookings/{booking.public_id}/pay/")
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.PENDING)
        self.assertEqual(booking.payment_status, Booking.PaymentStatus.UNPAID)
        self.assertEqual(VoucherEmail.objects.count(), 0)

    @override_settings(
        EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
        DEMO_VOUCHER_EMAIL_ENABLED=True,
        DEMO_VOUCHER_EMAIL_ALLOWLIST=["buyer_a@example.com"],
    )
    def test_recipient_rate_limit_is_shared_across_bookings(self) -> None:
        for _ in range(MAX_RECIPIENT_ATTEMPTS + 1):
            booking = Booking.objects.create(
                user=self.user_a, tour=self.tour, start_date=timezone.localdate(),
                traveler_name="Buyer A", traveler_email="buyer_a@example.com",
                total_price=Decimal("100.00"), status=Booking.Status.DEMO_CONFIRMED,
                payment_status=Booking.PaymentStatus.SIMULATED, requires_legacy_review=False,
                unit_price_snapshot=Decimal("100.00"), subtotal_snapshot=Decimal("100.00"),
                discount_percent_snapshot=0, discount_amount_snapshot=Decimal("0.00"),
            )
            VoucherEmail.objects.create(booking=booking, next_attempt_at=timezone.now())
        call_command("process_voucher_emails", stdout=StringIO())
        self.assertEqual(len(mail.outbox), MAX_RECIPIENT_ATTEMPTS)
        self.assertEqual(VoucherEmailRateLimit.objects.get().attempts, MAX_RECIPIENT_ATTEMPTS)
        remaining = VoucherEmail.objects.get(status=VoucherEmail.Status.PENDING)
        self.assertEqual(remaining.attempts, 0)
        self.assertGreater(remaining.next_attempt_at, timezone.now())


class PromoCodeConstraintTests(TestCase):
    def test_database_rejects_invalid_or_duplicate_codes(self) -> None:
        PromoCode.objects.create(code="SAVE", discount_percent=10)
        for code, discount_percent in (
            ("save", 10),
            (" OTHER ", 10),
            ("", 10),
            ("ZERO", 0),
            ("HUNDRED", 100),
        ):
            with (
                self.subTest(code=code, discount_percent=discount_percent),
                self.assertRaises(IntegrityError),
                transaction.atomic(),
            ):
                PromoCode.objects.create(code=code, discount_percent=discount_percent)


@skipUnlessDBFeature("has_select_for_update")
class ConcurrentBookingTests(TransactionTestCase):
    def test_only_one_concurrent_checkout_reserves_last_place(self) -> None:
        continent = Continent.objects.create(name="Europe")
        country = Country.objects.create(continent=continent, name="Spain")
        tour = Tour.objects.create(
            title="Last place",
            description="Demo",
            country=country,
            price=Decimal("100.00"),
            available_slots=1,
        )
        clients = []
        requests = []
        for index in range(2):
            user = User.objects.create_user(username=f"concurrent_{index}")
            client = Client()
            client.force_login(user)
            form = client.get(f"/bookings/checkout/{tour.slug}/").context["form"]
            clients.append(client)
            requests.append({
                "start_date": str(timezone.localdate() + timedelta(days=30)),
                "adults": "1",
                "children": "0",
                "traveler_name": "Test traveler",
                "traveler_email": "traveler@example.com",
                "idempotency_key": str(form.initial["idempotency_key"]),
                "quote_token": form.initial["quote_token"],
            })
        barrier = Barrier(2)

        def reserve(index: int) -> int:
            close_old_connections()
            try:
                barrier.wait(timeout=10)
                return clients[index].post(
                    f"/bookings/checkout/{tour.slug}/", requests[index]
                ).status_code
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as executor:
            statuses = list(executor.map(reserve, range(2)))
        tour.refresh_from_db()
        self.assertEqual(sorted(statuses), [302, 400])
        self.assertEqual(Booking.objects.count(), 1)
        self.assertEqual(tour.available_slots, 0)

    @override_settings(
        EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
        DEMO_VOUCHER_EMAIL_ENABLED=True,
        DEMO_VOUCHER_EMAIL_ALLOWLIST=["traveler@example.com"],
    )
    def test_concurrent_workers_claim_one_email_once(self) -> None:
        booking = Booking.objects.create(
            start_date=timezone.localdate(), traveler_name="Traveler",
            traveler_email="traveler@example.com", total_price=Decimal("100.00"),
            status=Booking.Status.DEMO_CONFIRMED, requires_legacy_review=False,
            unit_price_snapshot=Decimal("100.00"), subtotal_snapshot=Decimal("100.00"),
            discount_percent_snapshot=0, discount_amount_snapshot=Decimal("0.00"),
        )
        job = VoucherEmail.objects.create(booking=booking, next_attempt_at=timezone.now())
        barrier = Barrier(2)

        def process(_index: int) -> bool:
            close_old_connections()
            try:
                barrier.wait(timeout=10)
                return process_voucher_email(job.pk)
            finally:
                close_old_connections()

        with (
            patch("bookings.voucher_email.generate_booking_voucher_pdf", return_value=b"%PDF-demo"),
            patch("bookings.voucher_email.EmailMessage.send", return_value=1) as send,
            ThreadPoolExecutor(max_workers=2) as executor,
        ):
            results = list(executor.map(process, range(2)))
        self.assertEqual(sorted(results), [False, True])
        self.assertEqual(send.call_count, 1)
        job.refresh_from_db()
        self.assertEqual(job.status, VoucherEmail.Status.ACCEPTED)


class BookingMigrationTests(TransactionTestCase):
    migrate_from: ClassVar[list[tuple[str, str]]] = [("bookings", "0003_promocode")]
    migrate_to: ClassVar[list[tuple[str, str]]] = [("bookings", "0004_prepare_demo_booking")]

    def setUp(self) -> None:
        executor = MigrationExecutor(connection)
        executor.migrate(self.migrate_from)
        self.old_apps = executor.loader.project_state(self.migrate_from).apps

    def tearDown(self) -> None:
        old_promos = self.old_apps.get_model("bookings", "PromoCode")
        old_promos.objects.filter(code__in=["SAVE", "save", "INVALID"]).delete()
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())
        super().tearDown()

    def test_migration_requires_promo_review_and_preserves_legacy_bookings(self) -> None:
        old_booking = self.old_apps.get_model("bookings", "Booking")
        booking = old_booking.objects.create(
            start_date="2027-01-01",
            traveler_name="Test traveler",
            traveler_email="traveler@example.com",
            payment_status="paid",
            status="confirmed",
            total_price=Decimal("100.00"),
        )
        old_promos = self.old_apps.get_model("bookings", "PromoCode")
        old_promos.objects.create(code="SAVE", discount_percent=10)
        old_promos.objects.create(code="save", discount_percent=10)
        old_promos.objects.create(code="INVALID", discount_percent=100)

        with self.assertRaisesRegex(RuntimeError, "review invalid or duplicate codes"):
            MigrationExecutor(connection).migrate(self.migrate_to)

        old_promos.objects.filter(code="save").delete()
        with self.assertRaisesRegex(RuntimeError, "review invalid or duplicate codes"):
            MigrationExecutor(connection).migrate(self.migrate_to)

        old_promos.objects.filter(code="INVALID").delete()
        executor = MigrationExecutor(connection)
        executor.migrate(self.migrate_to)
        new_apps = executor.loader.project_state(self.migrate_to).apps
        migrated = new_apps.get_model("bookings", "Booking").objects.get(pk=booking.pk)
        self.assertEqual(migrated.payment_status, "paid")
        self.assertEqual(migrated.status, "confirmed")
        self.assertTrue(migrated.requires_legacy_review)
        self.assertIsNone(migrated.unit_price_snapshot)
        self.assertIsNone(migrated.reservation_expires_at)
        self.assertIsNone(migrated.idempotency_key)
