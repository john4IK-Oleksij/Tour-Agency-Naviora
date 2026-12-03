"""Idempotent management command to import tour guides from guides.json."""

import json
from decimal import Decimal
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import transaction
from django.utils.text import slugify

from accounts.models import GuideProfile, User


class Command(BaseCommand):
    help = "Import tour guides from a guides JSON file (with unusable passwords)."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument(
            "--file",
            type=str,
            required=True,
            help="Absolute or relative path to guides.json",
        )

    @transaction.atomic
    def handle(self, *args: Any, **options: Any) -> None:
        file_path = Path(options["file"]).resolve()
        if not file_path.exists():
            raise CommandError(f"File not found: {file_path}")

        guides_data = json.loads(file_path.read_text(encoding="utf-8"))
        imported_count = 0

        for idx, item in enumerate(guides_data, start=1):
            username = slugify(item.get("id") or item["name"])
            user, created = User.objects.get_or_create(
                username=username,
                defaults={
                    "first_name": item.get("name", username),
                    "email": f"{username}@naviora.local",
                    "role": User.Role.GUIDE,
                    "is_active": True,
                },
            )
            if created:
                # Zero hardcoded passwords: imported guide accounts cannot log in until activated
                user.set_unusable_password()
                user.save(update_fields=["password"])

            rating = min(
                Decimal("5.00"),
                max(Decimal("1.00"), Decimal(str(item.get("rating") or 4.8))),
            )
            experience = max(1, int(item.get("experience") or 3))
            daily_rate = Decimal(str(90 + (idx % 6) * 20))

            GuideProfile.objects.update_or_create(
                user=user,
                defaults={
                    "bio": item.get("bio", ""),
                    "languages": item.get("languages", []),
                    "experience_years": experience,
                    "daily_rate": daily_rate,
                    "rating": rating,
                    "contact_email": f"{username}@naviora.local",
                    "is_suspended": False,
                },
            )
            imported_count += 1

        self.stdout.write(
            self.style.SUCCESS(f"Imported {imported_count} tour guides.")
        )
