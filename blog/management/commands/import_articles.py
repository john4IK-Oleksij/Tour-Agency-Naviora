"""Idempotent management command to import blog articles from articles.json."""

import json
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import transaction

from blog.models import Article


class Command(BaseCommand):
    help = "Import blog articles from an articles JSON file."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument(
            "--file",
            type=str,
            required=True,
            help="Path to articles.json",
        )

    @transaction.atomic
    def handle(self, *args: Any, **options: Any) -> None:
        file_path = Path(options["file"]).resolve()
        if not file_path.exists():
            raise CommandError(f"File not found: {file_path}")

        items = json.loads(file_path.read_text(encoding="utf-8"))
        count = 0
        for item in items:
            title = item.get("title") or "Naviora Travel Story"
            excerpt = item.get("excerpt") or item.get("description") or ""
            content = item.get("content") or excerpt or title
            Article.objects.update_or_create(
                title=title,
                defaults={
                    "excerpt": excerpt[:500],
                    "content": content,
                    "is_published": True,
                },
            )
            count += 1

        self.stdout.write(self.style.SUCCESS(f"Imported {count} blog articles."))
