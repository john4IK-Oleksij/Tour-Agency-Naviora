"""Branded, colorful PDF Travel Voucher generator using ReportLab Platypus."""

import io
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from django.conf import settings
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from bookings.models import Booking

VOUCHER_FONT = "NotoSans"
pdfmetrics.registerFont(
    TTFont(VOUCHER_FONT, str(Path(settings.BASE_DIR) / "static" / "assets" / "fonts" / "NotoSans-Regular.ttf"))
)


def _draw_voucher_background(canvas: Canvas, doc: SimpleDocTemplate) -> None:
    """Draw demo branding and a prominent validity warning."""
    width, height = A4
    canvas.saveState()

    # Top brand green accent banner
    canvas.setFillColor(colors.HexColor("#4ac63f"))
    canvas.rect(0, height - 34 * mm, width, 34 * mm, stroke=0, fill=1)
    canvas.setFillColor(colors.white)
    canvas.setFont(VOUCHER_FONT, 20)
    canvas.drawString(20 * mm, height - 18 * mm, "NAVIORA TRAVEL")
    canvas.setFont(VOUCHER_FONT, 10)
    canvas.drawString(20 * mm, height - 26 * mm, "DEMO - NOT VALID FOR TRAVEL")

    # Bottom accent bar
    canvas.setFillColor(colors.HexColor("#23262f"))
    canvas.rect(0, 0, width, 12 * mm, stroke=0, fill=1)
    canvas.setFillColor(colors.white)
    canvas.setFont(VOUCHER_FONT, 8)
    canvas.drawString(
        20 * mm,
        4.5 * mm,
        "Fictional demo only. No payment has been taken.",
    )
    canvas.restoreState()


def generate_booking_voucher_pdf(booking: Booking) -> bytes:
    """Generate a colorful branded Naviora Travel PDF voucher in memory."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=20 * mm,
        leftMargin=20 * mm,
        topMargin=44 * mm,
        bottomMargin=22 * mm,
        title=f"Naviora Travel Voucher {booking.public_id}",
    )

    styles = getSampleStyleSheet()
    dark_title = colors.HexColor("#23262f")
    muted_text = colors.HexColor("#525866")

    subtitle_style = ParagraphStyle(
        "NavioraSub",
        parent=styles["Normal"],
        fontName=VOUCHER_FONT,
        fontSize=11,
        textColor=muted_text,
        spaceAfter=14,
    )
    value_style = ParagraphStyle(
        "VoucherValue", parent=styles["Normal"], fontName=VOUCHER_FONT, fontSize=10, leading=13
    )
    total_style = ParagraphStyle(
        "VoucherTotal", parent=value_style, fontSize=12, textColor=colors.white,
    )

    tour_name = (
        booking.tour.title
        if booking.tour is not None
        else (
            f"Custom Tour - {booking.custom_tour.destination_city.name}"
            if booking.custom_tour is not None
            else "Naviora Travel Package"
        )
    )
    guide_name = (
        booking.guide.user.get_full_name() or booking.guide.user.username
        if booking.guide is not None
        else "None"
    )

    rows: list[list[str]] = [
        ["Booking Reference", str(booking.public_id)],
        ["Tour", tour_name],
        ["Start Date", str(booking.start_date)],
        [
            "Travelers",
            f"{booking.total_guests} ({booking.adults} adults, {booking.children} children)",
        ],
        ["Tour Guide", guide_name],
        ["Traveler Name", booking.traveler_name],
        ["Traveler Email", booking.traveler_email],
        ["Payment", "Simulated - no payment taken"],
        ["Booking Status", booking.get_status_display()],
        ["Price per traveler", f"${booking.unit_price_snapshot}"],
        ["Subtotal", f"${booking.subtotal_snapshot}"],
        ["Promo code", booking.promo_code_snapshot or "None"],
        ["Discount", f"{booking.discount_percent_snapshot}% / ${booking.discount_amount_snapshot}"],
        ["Demo total", f"${booking.total_price}"],
    ]

    table_rows = [
        [label, Paragraph(escape(value), total_style if label == "Demo total" else value_style)]
        for label, value in rows
    ]
    table = Table(table_rows, colWidths=[55 * mm, 115 * mm])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -2), colors.HexColor("#f0fdf4")),
                ("BACKGROUND", (1, 0), (1, -2), colors.white),
                ("TEXTCOLOR", (0, 0), (0, -1), dark_title),
                ("FONTNAME", (0, 0), (-1, -1), VOUCHER_FONT),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("PADDING", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.6, colors.HexColor("#bbf7d0")),
                ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#4ac63f")),
                ("TEXTCOLOR", (0, -1), (-1, -1), colors.white),
                ("FONTSIZE", (0, -1), (-1, -1), 12),
            ]
        )
    )

    story: list[Any] = [
        Paragraph(
            "DEMO - NOT VALID FOR TRAVEL. This fictional trip is not a real booking.",
            subtitle_style,
        ),
        table,
        Spacer(1, 12 * mm),
        Paragraph(
            "Need assistance? Contact Naviora Travel Support with your Booking Reference.",
            subtitle_style,
        ),
    ]

    doc.build(story, onFirstPage=_draw_voucher_background, onLaterPages=_draw_voucher_background)
    return buffer.getvalue()
