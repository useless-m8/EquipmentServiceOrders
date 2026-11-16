from decimal import Decimal
from math import ceil

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.urls import reverse


class ServiceUser(models.Model):
    name = models.CharField("Имя", max_length=150)
    email = models.EmailField("Электронная почта")
    is_active = models.BooleanField("Активен", default=True)

    class Meta:
        ordering = ["name", "pk"]
        verbose_name = "пользователь сервиса"
        verbose_name_plural = "пользователи сервиса"

    def __str__(self):
        return self.name


class Booking(models.Model):
    user = models.ForeignKey(
        ServiceUser,
        on_delete=models.PROTECT,
        related_name="bookings",
        verbose_name="Пользователь",
    )
    equipment = models.ForeignKey(
        "equipment.Equipment",
        on_delete=models.PROTECT,
        related_name="bookings",
        verbose_name="Оборудование",
    )
    start = models.DateTimeField("Начало")
    end = models.DateTimeField("Окончание")
    is_cancelled = models.BooleanField("Отменено", default=False)
    hourly_rate = models.DecimalField(
        "Сохранённый тариф",
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0"))],
    )

    class Meta:
        ordering = ["-start", "-pk"]
        verbose_name = "бронирование"
        verbose_name_plural = "бронирования"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(end__gt=models.F("start")),
                name="booking_end_after_start",
            ),
            models.CheckConstraint(
                condition=models.Q(hourly_rate__gte=0),
                name="booking_rate_gte_0",
            ),
        ]
        indexes = [models.Index(fields=["equipment", "start", "end"])]

    def __str__(self):
        return f"Бронь №{self.pk}: {self.equipment}"

    @property
    def cost(self):
        hours = ceil((self.end - self.start).total_seconds() / 3600)
        return self.hourly_rate * max(hours, 0)

    @property
    def user_name(self):
        return self.user.name

    @property
    def equipment_name(self):
        return self.equipment.name

    def clean(self):
        super().clean()
        if self.start and self.end and self.end <= self.start:
            raise ValidationError(
                {"end": "Конец периода должен быть позже начала."}
            )

    def get_absolute_url(self):
        return reverse("bookings:detail", args=[self.pk])
