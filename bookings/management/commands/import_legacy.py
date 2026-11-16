"""Import the PR7 SQLite database without changing its records."""

from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from bookings.models import Booking, ServiceUser
from db.database import get_connection
from equipment.models import Equipment


class Command(BaseCommand):
    help = "Перенос пользователей, техники и броней из SQLite ПР7 в ORM"

    def add_arguments(self, parser):
        parser.add_argument(
            "--database", type=Path, default=settings.SERVICE_DATABASE_FILE
        )

    @transaction.atomic
    def handle(self, *args, **options):
        path = options["database"]
        if not path.is_file():
            raise CommandError(f"База не найдена: {path}")
        counts = [0, 0, 0]
        with get_connection(path) as conn:
            for i, (table, model, fields) in enumerate(
                [
                    ("users", ServiceUser, ["name", "email", "is_active"]),
                    (
                        "equipment",
                        Equipment,
                        ["name", "hourly_rate", "is_working"],
                    ),
                    (
                        "bookings",
                        Booking,
                        [
                            "user_id",
                            "equipment_id",
                            "start",
                            "end",
                            "hourly_rate",
                            "is_cancelled",
                        ],
                    ),
                ]
            ):
                for row in conn.execute(f"SELECT * FROM {table}"):
                    values = {key: row[key] for key in fields}
                    for key in ("start", "end"):
                        if key in values:
                            value = parse_datetime(values[key])
                            if value is None:
                                raise CommandError(
                                    f"Некорректная дата: {row['id']}"
                                )
                            values[key] = (
                                timezone.make_aware(value)
                                if timezone.is_naive(value)
                                else value
                            )
                    # On PR10 the old boolean is converted to TextChoices.
                    if model is Booking and hasattr(Booking, "Status"):
                        values["status"] = (
                            Booking.Status.CANCELLED
                            if values.pop("is_cancelled")
                            else Booking.Status.ACTIVE
                        )
                    obj, created = model.objects.get_or_create(
                        pk=row["id"],
                        defaults=values,
                    )
                    if created:
                        obj.full_clean()
                        counts[i] += 1
        self.stdout.write(
            self.style.SUCCESS(
                f"Добавлено: пользователей {counts[0]}, техники {counts[1]}, "
                f"броней {counts[2]}. Существующие ID сохранены."
            )
        )
