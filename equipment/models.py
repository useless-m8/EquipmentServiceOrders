from decimal import Decimal

from django.core.validators import MinValueValidator
from django.core.validators import FileExtensionValidator
from django.db import models
from django.urls import reverse
from django.utils.text import slugify
from unidecode import unidecode

from equipment.validators import image_size


class Equipment(models.Model):
    image = models.ImageField(
        "Изображение",
        upload_to="equipment/%Y/%m/",
        blank=True,
        validators=[
            image_size,
            FileExtensionValidator(["jpg", "jpeg", "png", "webp"]),
        ],
    )
    slug = models.SlugField("Адрес", max_length=220, unique=True, blank=True)
    is_premium = models.GeneratedField(
        expression=models.Case(
            models.When(hourly_rate__gte=300, then=models.Value(True)),
            default=models.Value(False),
            output_field=models.BooleanField(),
        ),
        output_field=models.BooleanField(),
        db_persist=True,
        verbose_name="Тариф от 300 рублей",
    )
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
        return reverse("equipment:slug_detail", args=[self.slug])

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(unidecode(self.name))[:180] or "equipment"
            self.slug = base
            suffix = 2
            while (
                type(self)
                .objects.filter(slug=self.slug)
                .exclude(
                    pk=self.pk,
                )
                .exists()
            ):
                self.slug = f"{base}-{suffix}"
                suffix += 1
        super().save(*args, **kwargs)
