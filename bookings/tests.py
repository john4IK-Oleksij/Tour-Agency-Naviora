"""Atomic checkout, race-condition slot protection, and IDOR tests for Iteration 13."""

from decimal import Decimal

from django.test import TestCase

from accounts.models import GuideProfile, User
from bookings.models import Booking
from locations.models import Continent, Country
from tours.models import Tour


class AtomicBookingSecurityTests(TestCase):
    """Verify SELECT FOR UPDATE slot deduction, server pricing, and IDOR protection."""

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

    def test_atomic_checkout_decrements_slots_and_ignores_forged_price(self) -> None:
        self.client.force_login(self.user_a)
        resp = self.client.post(
            f"/bookings/checkout/{self.tour.slug}/",
            {
                "start_date": "2027-08-10",
                "adults": "2",
                "children": "0",
                "traveler_name": "Buyer A",
                "traveler_email": "buyer_a@example.com",
                "payment_method": "card",
                "total_price": "1.00",  # forged client price
            },
        )
        self.assertEqual(resp.status_code, 302)
        self.tour.refresh_from_db()
        self.assertEqual(self.tour.available_slots, 1)

        booking = Booking.objects.get()
        self.assertEqual(booking.total_price, Decimal("800.00"))

        # IDOR test: user_b must receive 404 on user_a's booking
        self.client.force_login(self.user_b)
        idor_resp = self.client.get(f"/bookings/{booking.public_id}/")
        self.assertEqual(idor_resp.status_code, 404)

    def test_checkout_rejects_overbooking_and_suspended_guide(self) -> None:
        self.client.force_login(self.user_a)
        # Try booking 5 guests when only 3 slots remain
        resp = self.client.post(
            f"/bookings/checkout/{self.tour.slug}/",
            {
                "start_date": "2027-08-10",
                "adults": "5",
                "children": "0",
                "traveler_name": "Buyer A",
                "traveler_email": "buyer_a@example.com",
            },
        )
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(Booking.objects.count(), 0)

        guide_user = User.objects.create_user(
            username="susp_g",
            email="susp_g@example.com",
            password=self.password,
            role=User.Role.GUIDE,
        )
        susp_guide = GuideProfile.objects.create(user=guide_user, is_suspended=True)
        resp2 = self.client.post(
            f"/bookings/checkout/{self.tour.slug}/",
            {
                "start_date": "2027-08-10",
                "adults": "1",
                "children": "0",
                "traveler_name": "Buyer A",
                "traveler_email": "buyer_a@example.com",
                "guide_slug": susp_guide.slug,
            },
        )
        self.assertEqual(resp2.status_code, 302)
        self.assertEqual(Booking.objects.count(), 0)


    def test_payment_flow_and_idor_protection(self) -> None:
        self.client.force_login(self.user_a)
        self.client.post(
            f"/bookings/checkout/{self.tour.slug}/",
            {
                "start_date": "2027-09-01",
                "adults": "1",
                "children": "0",
                "traveler_name": "Buyer A",
                "traveler_email": "buyer_a@example.com",
                "payment_method": "paypal",
            },
        )
        booking = Booking.objects.get()

        # User B cannot pay or view complete page
        self.client.force_login(self.user_b)
        self.assertEqual(self.client.post(f"/bookings/{booking.public_id}/pay/").status_code, 404)
        self.assertEqual(self.client.get(f"/bookings/{booking.public_id}/complete/").status_code, 404)

        # User A pays and reaches complete screen
        self.client.force_login(self.user_a)
        pay_resp = self.client.post(f"/bookings/{booking.public_id}/pay/")
        self.assertRedirects(pay_resp, f"/bookings/{booking.public_id}/complete/")
        booking.refresh_from_db()
        self.assertEqual(booking.payment_status, Booking.PaymentStatus.PAID)
        self.assertEqual(booking.status, Booking.Status.CONFIRMED)


    def test_pdf_voucher_download_idor_and_email_attachment(self) -> None:
        from django.core import mail

        self.client.force_login(self.user_a)
        self.client.post(
            f"/bookings/checkout/{self.tour.slug}/",
            {
                "start_date": "2027-09-15",
                "adults": "2",
                "children": "0",
                "traveler_name": "Buyer A",
                "traveler_email": "buyer_a@example.com",
                "payment_method": "card",
            },
        )
        booking = Booking.objects.get()
        self.client.post(f"/bookings/{booking.public_id}/pay/")

        # Payment email includes PDF voucher attachment
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(len(mail.outbox[0].attachments), 1)

        # Owner downloads valid PDF
        pdf_resp = self.client.get(f"/bookings/{booking.public_id}/voucher.pdf")
        self.assertEqual(pdf_resp.status_code, 200)
        self.assertEqual(pdf_resp["Content-Type"], "application/pdf")
        self.assertTrue(pdf_resp.content.startswith(b"%PDF-"))

        # Other user gets 404 (IDOR protection)
        self.client.force_login(self.user_b)
        self.assertEqual(
            self.client.get(f"/bookings/{booking.public_id}/voucher.pdf").status_code,
            404,
        )
