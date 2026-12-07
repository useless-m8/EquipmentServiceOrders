from bookings.test_helpers import login_service_user
from datetime import timedelta
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from django.core.management import call_command
from django.db.models.deletion import ProtectedError
from django.test import TestCase
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from bookings.models import Booking, ServiceUser
from db.import_json import import_data
from equipment.models import Equipment


class ORMTests(TestCase):
    def setUp(self):
        self.user = ServiceUser.objects.create(
            name="Анна", email="a@example.com"
        )
        self.item = Equipment.objects.create(name="Камера", hourly_rate="100")
        self.start = timezone.now() + timedelta(days=2)
        self.booking = Booking.objects.create(
            user=self.user,
            equipment=self.item,
            start=self.start,
            end=self.start + timedelta(minutes=90),
            hourly_rate="100",
        )

        self.account = login_service_user(self.client, self.user)

    def test_reverse_relationships_and_protected_delete(self):
        self.assertEqual(self.item.bookings.get(), self.booking)
        self.assertEqual(self.user.bookings.get(), self.booking)
        with self.assertRaises(ProtectedError):
            self.item.delete()

    def test_saved_rate_and_rounded_cost(self):
        self.item.hourly_rate = 300
        self.item.save()
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.cost, 200)

    def test_crud(self):
        item = Equipment.objects.create(name="Тест", hourly_rate=0)
        item.name = "Обновлено"
        item.save()
        self.assertEqual(Equipment.objects.get(pk=item.pk).name, "Обновлено")
        item.delete()
        self.assertFalse(Equipment.objects.filter(name="Обновлено").exists())

    def test_filters_sort_and_pagination_preserve_parameters(self):
        Equipment.objects.bulk_create(
            [
                Equipment(
                    name=f"Камера {i:02}", hourly_rate=i, slug=f"camera-{i}"
                )
                for i in range(12)
            ]
        )
        response = self.client.get(
            "/equipment/",
            {
                "q": "КАМЕРА",
                "sort": "rate",
                "page": "2",
                "max_rate": "100",
            },
        )
        self.assertEqual(response.context["page_obj"].number, 2)
        self.assertIn("sort=rate", response.context["query_params"])
        self.assertIn("max_rate=100", response.context["query_params"])

    def test_related_query_does_not_grow_with_rows(self):
        with CaptureQueriesContext(connection) as baseline:
            self.client.get("/bookings/")
        Booking.objects.bulk_create(
            [
                Booking(
                    user=self.user,
                    owner=self.account,
                    equipment=self.item,
                    start=self.start + timedelta(days=i),
                    end=self.start + timedelta(days=i, hours=1),
                    hourly_rate=100,
                )
                for i in range(1, 5)
            ]
        )
        with CaptureQueriesContext(connection) as measured:
            self.client.get("/bookings/")
        self.assertEqual(len(measured), len(baseline))

    def test_invalid_query_and_missing_object(self):
        for params in (
            {"date": "bad"},
            {"user": "x"},
            {"page": "bad"},
            {"sort": "not_a_field"},
        ):
            self.assertEqual(
                self.client.get("/bookings/", params).status_code, 200
            )
        self.assertEqual(self.client.get("/bookings/99999/").status_code, 404)

    def test_import_is_idempotent_and_preserves_ids(self):
        with TemporaryDirectory(dir=".tmp") as directory:
            path = Path(directory) / "legacy.sqlite3"
            import_data(Path("data/example.json"), path)
            # Import into an empty target; source is never edited.
            Booking.objects.all().delete()
            Equipment.objects.all().delete()
            ServiceUser.objects.all().delete()
            call_command("import_legacy", database=path, stdout=StringIO())
            counts = (
                ServiceUser.objects.count(),
                Equipment.objects.count(),
                Booking.objects.count(),
            )
            call_command("import_legacy", database=path, stdout=StringIO())
            self.assertEqual(
                counts,
                (
                    ServiceUser.objects.count(),
                    Equipment.objects.count(),
                    Booking.objects.count(),
                ),
            )
            self.assertEqual(Booking.objects.get(pk=1).equipment_id, 1)
