"""Forms for registration with Mass Assignment protection."""

from typing import Any, ClassVar

from django import forms
from django.contrib.auth.forms import UserCreationForm

from accounts.models import GuideInquiry, User


class TravelerRegistrationForm(UserCreationForm):
    """Public registration form strictly limited to traveler-safe fields."""

    email = forms.EmailField(
        required=True,
        label="Email",
        widget=forms.EmailInput(
            attrs={"class": "auth-split__input", "placeholder": "Enter your email"}
        ),
    )
    phone = forms.CharField(
        required=False,
        max_length=20,
        label="Phone",
        widget=forms.TextInput(
            attrs={"class": "auth-split__input", "placeholder": "Phone (optional)"}
        ),
    )
    is_subscribed = forms.BooleanField(
        required=False,
        label="Subscribe to weekly travel deals and updates",
        widget=forms.CheckboxInput(attrs={"class": "auth-split__checkbox"}),
    )

    class Meta:
        model = User
        fields = ("username", "email", "phone", "is_subscribed")
        widgets: ClassVar[dict[str, forms.Widget]] = {
            "username": forms.TextInput(
                attrs={"class": "auth-split__input", "placeholder": "Username"}
            ),
        }

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.fields["password1"].widget.attrs.update(
            {"class": "auth-split__input", "placeholder": "Password"}
        )
        self.fields["password2"].widget.attrs.update(
            {"class": "auth-split__input", "placeholder": "Confirm password"}
        )

    def clean_email(self) -> str:
        email: str = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("A user with this email already exists.")
        return email

    def save(self, commit: bool = True) -> User:
        user: User = super().save(commit=False)
        # Enforce traveler role regardless of any tampered POST payload
        user.role = User.Role.TRAVELER
        user.email = self.cleaned_data["email"]
        user.phone = self.cleaned_data.get("phone", "")
        user.is_subscribed = self.cleaned_data.get("is_subscribed", False)
        if commit:
            user.save()
        return user


class GuideInquiryForm(forms.ModelForm):
    """Form for travelers to send a direct question to a Tour Guide."""

    class Meta:
        model = GuideInquiry
        fields = ("sender_name", "sender_email", "message")
        widgets: ClassVar[dict[str, forms.Widget]] = {
            "sender_name": forms.TextInput(
                attrs={"class": "auth-split__input", "placeholder": "Your name"}
            ),
            "sender_email": forms.EmailInput(
                attrs={"class": "auth-split__input", "placeholder": "Your email"}
            ),
            "message": forms.Textarea(
                attrs={
                    "class": "auth-split__input",
                    "rows": 4,
                    "placeholder": "Ask about availability, custom routes, or languages...",
                }
            ),
        }


class ProfileUpdateForm(forms.ModelForm):
    """Profile settings form with strict allowlisted fields (Mass Assignment protection)."""

    class Meta:
        model = User
        fields = ("first_name", "last_name", "email", "phone", "avatar", "is_subscribed")
        widgets: ClassVar[dict[str, forms.Widget]] = {
            "first_name": forms.TextInput(
                attrs={"class": "builder-section__input", "placeholder": "First name"}
            ),
            "last_name": forms.TextInput(
                attrs={"class": "builder-section__input", "placeholder": "Last name"}
            ),
            "email": forms.EmailInput(
                attrs={"class": "builder-section__input", "placeholder": "Email"}
            ),
            "phone": forms.TextInput(
                attrs={"class": "builder-section__input", "placeholder": "+380..."}
            ),
        }
