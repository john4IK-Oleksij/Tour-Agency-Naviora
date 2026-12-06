"""Blog Article model with public_id and slug-shortuuid."""

import uuid
from typing import Any, ClassVar

from django.conf import settings
from django.db import models
from django.utils.text import slugify

from accounts.validators import validate_image_file


class Article(models.Model):
    """Travel blog article published by Naviora Travel."""

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    slug = models.SlugField(max_length=255, unique=True, blank=True)
    title = models.CharField(max_length=220)
    excerpt = models.TextField(max_length=500, blank=True)
    content = models.TextField()
    image = models.ImageField(
        upload_to="blog/%Y/%m/",
        blank=True,
        null=True,
        validators=[validate_image_file],
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="articles",
    )
    is_published = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering: ClassVar[list[str]] = ["-created_at"]

    def save(self, *args: Any, **kwargs: Any) -> None:
        if not self.slug:
            base = slugify(self.title) or "article"
            self.slug = f"{base}-{str(self.public_id)[:8]}"
        super().save(*args, **kwargs)

    @property
    def display_image_url(self) -> str:
        if self.image:
            return self.image.url
        num = ((self.pk or 1) - 1) % 10 + 1
        return f"/static/img/blog/blog-{num:02d}.jpg"

    def __str__(self) -> str:
        return self.title


class NewsletterSubscriber(models.Model):
    """Email subscriber for the Naviora Travel newsletter."""

    email = models.EmailField(unique=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering: ClassVar[list[str]] = ["-created_at"]

    def __str__(self) -> str:
        return self.email


class ContactInquiry(models.Model):
    name = models.CharField(max_length=150)
    email = models.EmailField()
    message = models.TextField(max_length=2000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering: ClassVar[list[str]] = ["-created_at"]

    def __str__(self) -> str:
        return f"Contact inquiry {self.pk}"
