from django.core.exceptions import ValidationError


def image_size(value):
    if value.size > 5 * 1024 * 1024:
        raise ValidationError("Максимальный размер изображения — 5 МБ.")
