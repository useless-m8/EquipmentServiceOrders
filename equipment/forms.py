from datetime import datetime, time, timedelta

from django import forms
from django.utils import timezone

from equipment.models import Equipment


class AvailabilityForm(forms.Form):
    date = forms.DateField(required=False)
    start = forms.DateTimeField(required=False)
    end = forms.DateTimeField(required=False)

    def clean(self):
        data = super().clean()
        if data.get("date"):
            data["start"] = timezone.make_aware(
                datetime.combine(
                    data["date"],
                    time.min,
                )
            )
            try:
                data["end"] = data["start"] + timedelta(days=1)
            except OverflowError:
                raise forms.ValidationError("Дата вне допустимого диапазона.")
        if not data.get("start") or not data.get("end"):
            raise forms.ValidationError(
                "Заполните дату или начало и конец периода."
            )
        if data["end"] <= data["start"]:
            raise forms.ValidationError(
                "Конец периода должен быть позже начала."
            )
        return data


class EquipmentImageForm(forms.ModelForm):
    class Meta:
        model = Equipment
        fields = ("image",)
        widgets = {
            "image": forms.ClearableFileInput(
                attrs={
                    "class": "form-control",
                    "accept": "image/png,image/jpeg,image/webp",
                },
            )
        }
