"""Custom field validators for accounts app."""

from pathlib import Path
from typing import Any

from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator

MAX_IMAGE_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB
ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}

phone_validator = RegexValidator(
    regex=r"^\+?[0-9\s\-()]{7,20}$",
    message="Введіть коректний номер телефону (7–20 символів).",
)


def validate_image_file(file: Any) -> None:
    """Validate uploaded image extension and size (max 5 MB)."""
    ext = Path(file.name).suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise ValidationError(
            "Непідтримуваний формат зображення. Дозволено: JPG, PNG, WEBP."
        )
    if getattr(file, "size", 0) > MAX_IMAGE_SIZE_BYTES:
        raise ValidationError("Максимальний розмір зображення — 5 МБ.")
