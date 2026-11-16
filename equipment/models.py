from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models
from django.urls import reverse


class Equipment(models.Model):
    name = models.CharField("Название", max_length=200)
    hourly_rate = models.DecimalField(
        "Тариф за час",
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0"))],
    )
    is_working = models.BooleanField("Исправно", default=True)

    class Meta:
        ordering = ["name", "pk"]
        verbose_name = "оборудование"
        verbose_name_plural = "оборудование"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(hourly_rate__gte=0),
                name="equipment_rate_gte_0",
            )
        ]

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("equipment:detail", args=[self.pk])
