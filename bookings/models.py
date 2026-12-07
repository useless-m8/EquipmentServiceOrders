from decimal import Decimal
from math import ceil

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.urls import reverse


class ServiceUser(models.Model):
    account = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        null=True, blank=True, related_name="service_profile",
        verbose_name="Учётная запись",
    )
    name = models.CharField("Имя", max_length=150)
    email = models.EmailField("Электронная почта")
    is_active = models.BooleanField("Активен", default=True)

    class Meta:
        ordering = ["name", "pk"]
        verbose_name = "пользователь сервиса"
        verbose_name_plural = "пользователи сервиса"

    def __str__(self):
        return self.name


class BookingQuerySet(models.QuerySet):
    def active(self):
        return self.filter(status="active")

    def cancelled(self):
        return self.filter(status="cancelled")

    def completed(self):
        return self.filter(status="completed")

    def with_related(self):
        return self.select_related("user", "equipment")

    def overlapping(self, start, end):
        return self.active().filter(start__lt=end, end__gt=start)

    def on_date(self, day):
        from datetime import datetime, time, timedelta
        from django.utils import timezone

        start = timezone.make_aware(datetime.combine(day, time.min))
        return self.filter(start__lt=start + timedelta(days=1), end__gt=start)


class Booking(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        null=True, blank=True, related_name="owned_bookings",
        verbose_name="Владелец учётной записи",
    )

    class Status(models.TextChoices):
        ACTIVE = "active", "Подтверждено"
        CANCELLED = "cancelled", "Отменено"
        COMPLETED = "completed", "Завершено"

    status = models.CharField(
        "Статус", max_length=10, choices=Status.choices, default=Status.ACTIVE
    )
    objects = BookingQuerySet.as_manager()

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
    hourly_rate = models.DecimalField(
        "Сохранённый тариф",
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0"))],
    )

    class Meta:
        ordering = ["-start", "-pk"]
        permissions = [("cancel_booking", "Может отменять любые бронирования")]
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
    def is_cancelled(self):
        return self.status == self.Status.CANCELLED

    def cancel(self):
        if self.status == self.Status.ACTIVE:
            self.status = self.Status.CANCELLED
            self.save(update_fields=["status"])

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
        if not self.start or not self.end:
            return
        if self.end <= self.start:
            raise ValidationError(
                {"end": "Конец периода должен быть позже начала."}
            )
        if self.status != self.Status.ACTIVE:
            return
        if self.equipment_id and not self.equipment.is_working:
            raise ValidationError({"equipment": "Оборудование неисправно."})
        if self.user_id and not self.user.is_active:
            raise ValidationError({"user": "Пользователь неактивен."})
        if (
            self.equipment_id
            and Booking.objects.overlapping(
                self.start,
                self.end,
            )
            .filter(equipment_id=self.equipment_id)
            .exclude(pk=self.pk)
            .exists()
        ):
            raise ValidationError("Оборудование занято на выбранный период.")

    def get_absolute_url(self):
        return reverse("bookings:detail", args=[self.pk])
