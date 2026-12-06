"""Server-side pricing for ready-made demo tours."""

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from django.core.exceptions import ValidationError

from bookings.models import PromoCode
from tours.models import Tour

CENT = Decimal("0.01")
MAX_BOOKING_PRICE = Decimal("99999999.99")


@dataclass(frozen=True)
class BookingQuote:
    unit_price: Decimal
    guests: int
    subtotal: Decimal
    promo_code: str
    discount_percent: int
    discount_amount: Decimal
    total: Decimal

    def confirmation_data(self) -> dict[str, str | int]:
        return {
            "unit_price": str(self.unit_price),
            "guests": self.guests,
            "promo_code": self.promo_code,
            "discount_percent": self.discount_percent,
            "total": str(self.total),
        }


def calculate_booking_quote(
    tour: Tour, guests: int, promo_code: str = "", *, lock_promo: bool = False
) -> BookingQuote:
    if guests < 1 or guests > tour.max_guests:
        raise ValidationError("The number of travelers exceeds the tour limit.")

    code = promo_code.strip()
    percent = 0
    if code:
        promos = PromoCode.objects.filter(code__iexact=code, is_active=True)
        if lock_promo:
            promos = promos.select_for_update()
        promo = promos.first()
        if promo is None:
            raise ValidationError("This promo code is invalid or inactive.")
        code = promo.code
        percent = promo.discount_percent

    subtotal = (tour.price * guests).quantize(CENT, rounding=ROUND_HALF_UP)
    if subtotal > MAX_BOOKING_PRICE:
        raise ValidationError("The total price exceeds the supported amount.")
    discount = (subtotal * Decimal(percent) / 100).quantize(
        CENT, rounding=ROUND_HALF_UP
    )
    total = subtotal - discount
    if total <= 0:
        raise ValidationError("This promo code cannot be applied to this amount.")
    return BookingQuote(tour.price, guests, subtotal, code, percent, discount, total)
