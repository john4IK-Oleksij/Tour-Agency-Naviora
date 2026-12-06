"""Contact form validation."""

from typing import ClassVar

from django import forms

from blog.models import ContactInquiry


class ContactForm(forms.ModelForm):
    class Meta:
        model = ContactInquiry
        fields = ("name", "email", "message")
        widgets: ClassVar[dict[str, forms.Widget]] = {
            "name": forms.TextInput(attrs={"class": "contact-figma__input"}),
            "email": forms.EmailInput(attrs={"class": "contact-figma__input"}),
            "message": forms.Textarea(attrs={"class": "contact-figma__textarea", "rows": 5}),
        }
