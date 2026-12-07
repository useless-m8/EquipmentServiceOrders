from django import forms
from django.utils import timezone

from bookings.models import Booking, ServiceUser
from equipment.models import Equipment


class StyledForm:
    def style_fields(self):
        for field in self.fields.values():
            field.widget.attrs["class"] = (
                "form-select"
                if isinstance(field.widget, forms.Select)
                else "form-control"
            )


class BookingFilterForm(StyledForm, forms.Form):
    q = forms.CharField(
        label="Поиск по пользователю или оборудованию",
        max_length=200,
        required=False,
    )
    date = forms.DateField(
        label="Дата",
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}),
    )
    equipment = forms.ModelChoiceField(
        label="Оборудование",
        queryset=Equipment.objects.all(),
        required=False,
    )
    status = forms.ChoiceField(
        label="Статус",
        choices=[("", "Все")] + Booking.Status.choices,
        required=False,
    )
    sort = forms.ChoiceField(
        label="Сортировка",
        required=False,
        choices=[
            ("-date", "Сначала новые"),
            ("date", "Сначала старые"),
            ("equipment", "По оборудованию"),
        ],
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.style_fields()

    def clean_date(self):
        day = self.cleaned_data.get("date")
        if day and day.year >= 9999:
            raise forms.ValidationError("Выберите дату до 9999 года.")
        return day


class BookingForm(StyledForm, forms.ModelForm):
    class Meta:
        model = Booking
        fields = ("user", "equipment", "start", "end")
        labels = {
            "user": "Пользователь",
            "equipment": "Оборудование",
            "start": "Начало аренды",
            "end": "Окончание аренды",
        }
        widgets = {
            "start": forms.DateTimeInput(
                format="%Y-%m-%dT%H:%M", attrs={"type": "datetime-local"}
            ),
            "end": forms.DateTimeInput(
                format="%Y-%m-%dT%H:%M", attrs={"type": "datetime-local"}
            ),
        }
        help_texts = {
            "start": "Московское время. Начало не должно быть в прошлом.",
            "end": "Каждый начатый час оплачивается полностью.",
        }

    def __init__(self, *args, **kwargs):
        account = kwargs.pop("account", None)
        super().__init__(*args, **kwargs)
        if account is not None:
            from users.services import service_user_for

            self.instance.user = service_user_for(account)
            self.instance.owner = account
            self.fields.pop("user")
        self.original_equipment_id = self.instance.equipment_id
        self.original_start = self.instance.start
        if "user" in self.fields:
            self.fields["user"].queryset = ServiceUser.objects.filter(
                is_active=True
            )
        self.fields["equipment"].queryset = Equipment.objects.filter(
            is_working=True
        )
        self.style_fields()

    def clean_start(self):
        value = self.cleaned_data["start"]
        if value < timezone.now() and value != self.original_start:
            raise forms.ValidationError(
                "Начало бронирования не может быть в прошлом."
            )
        return value

    def clean(self):
        data = super().clean()
        item = data.get("equipment")
        if item and (
            not self.instance.pk or item.pk != self.original_equipment_id
        ):
            self.instance.hourly_rate = item.hourly_rate
        if data.get("start") and data.get("end"):
            if data["end"] <= data["start"]:
                self.add_error(
                    "end", "Конец периода должен быть позже начала."
                )
        return data
