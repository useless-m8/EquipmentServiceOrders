from datetime import timedelta

from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase
from django.utils import timezone


class StatusMigrationTests(TransactionTestCase):
    def test_legacy_statuses_preserve_rows_and_relationships(self):
        executor = MigrationExecutor(connection)
        latest = executor.loader.graph.leaf_nodes()
        old = [("equipment", "0001_initial"), ("bookings", "0001_initial")]
        try:
            executor.migrate(old)
            apps = executor.loader.project_state(old).apps
            user = apps.get_model("bookings", "ServiceUser").objects.create(
                name="Тест",
                email="test@example.com",
            )
            item = apps.get_model("equipment", "Equipment").objects.create(
                name="Камера",
                hourly_rate=100,
            )
            Booking = apps.get_model("bookings", "Booking")
            start = timezone.now()
            ids = [
                Booking.objects.create(
                    user_id=user.pk,
                    equipment_id=item.pk,
                    start=start,
                    end=start + timedelta(hours=1),
                    hourly_rate=100,
                    is_cancelled=cancelled,
                ).pk
                for cancelled in (False, True)
            ]
            executor = MigrationExecutor(connection)
            executor.migrate(latest)
            apps = executor.loader.project_state(latest).apps
            Booking = apps.get_model("bookings", "Booking")
            self.assertEqual(
                list(
                    Booking.objects.order_by("pk").values_list(
                        "status", flat=True
                    )
                ),
                ["active", "cancelled"],
            )
            self.assertEqual(
                list(
                    Booking.objects.order_by("pk").values_list(
                        "pk",
                        flat=True,
                    )
                ),
                ids,
            )
            self.assertTrue(
                all(
                    row.equipment_id == item.pk
                    for row in Booking.objects.all()
                )
            )
        finally:
            MigrationExecutor(connection).migrate(latest)
