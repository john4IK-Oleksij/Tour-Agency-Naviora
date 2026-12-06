"""Validated input for ready-made demo bookings."""

from django import forms
from django.utils import timezone

from accounts.models import GuideProfile
from accounts.validators import phone_validator
from tours.models import Tour


class TourCheckoutForm(forms.Form):
    start_date = forms.DateField(widget=forms.DateInput(attrs={"type": "date"}))
    adults = forms.IntegerField(min_value=1)
    children = forms.IntegerField(min_value=0)
    traveler_name = forms.CharField(max_length=150)
    traveler_email = forms.EmailField(max_length=254)
    traveler_phone = forms.CharField(
        max_length=20, required=False, validators=[phone_validator]
    )
    guide_slug = forms.SlugField(required=False)
    promo_code = forms.CharField(max_length=32, required=False)
    idempotency_key = forms.UUIDField(widget=forms.HiddenInput)
    quote_token = forms.CharField(max_length=4096, widget=forms.HiddenInput, required=False)

    def __init__(self, *args, tour: Tour, **kwargs):
        super().__init__(*args, **kwargs)
        self.tour = tour
        for field in self.visible_fields():
            field.field.widget.attrs["class"] = "builder-section__input"

    def clean_start_date(self):
        start_date = self.cleaned_data["start_date"]
        if start_date < timezone.localdate():
            raise forms.ValidationError("The start date cannot be in the past.")
        return start_date

    def clean_guide_slug(self):
        slug = self.cleaned_data["guide_slug"]
        if slug and not GuideProfile.objects.filter(
            slug=slug,
            is_suspended=False,
            user__is_active=True,
            countries=self.tour.country,
        ).exists():
            raise forms.ValidationError("The selected guide is not available for this tour.")
        return slug

    def clean(self):
        cleaned_data = super().clean()
        if cleaned_data is None:
            return cleaned_data
        adults = cleaned_data.get("adults")
        children = cleaned_data.get("children")
        if (
            adults is not None
            and children is not None
            and adults + children > self.tour.max_guests
        ):
            raise forms.ValidationError("The number of travelers exceeds the tour limit.")
        return cleaned_data
