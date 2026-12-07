from bookings.test_helpers import login_service_user
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory

from django.test import TestCase, override_settings
from django.urls import reverse

from core.models import Booking, Equipment, Period, User
from core.storage import save_data
from db.import_json import import_data
from db.database import QUERIES, get_connection
from django.core.management import call_command
from equipment.models import Equipment as ORMEquipment
from bookings.models import Booking as ORMBooking, ServiceUser


class EquipmentPagesTests(TestCase):
    def setUp(self) -> None:
        self.user = User(1, "Иван", "ivan@example.com")
        self.equipment = Equipment(1, "Проектор", Decimal("250.00"))
        self.period = Period(
            datetime(2026, 10, 15, 9), datetime(2026, 10, 15, 12)
        )
        self.booking = Booking(1, self.user, self.equipment, self.period)
        temp_root = Path(__file__).resolve().parents[1] / ".tmp"
        temp_root.mkdir(exist_ok=True)
        directory = TemporaryDirectory(dir=temp_root)
        self.addCleanup(directory.cleanup)
        self.data_file = Path(directory.name) / "service.json"
        self.database = Path(directory.name) / "service.sqlite3"
        settings = override_settings(SERVICE_DATABASE_FILE=self.database)
        settings.enable()
        self.addCleanup(settings.disable)
        save_data(
            self.data_file, [self.user], [self.equipment], [self.booking]
        )
        import_data(self.data_file, self.database)
        call_command("import_legacy", database=self.database, verbosity=0)

        self.account = login_service_user(
            self.client, ServiceUser.objects.get(pk=self.user.id)
        )

    def test_main_pages(self) -> None:
        for name in ("homepage:index", "equipment:list", "bookings:list"):
            with self.subTest(name=name):
                response = self.client.get(reverse(name))
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, "<html", html=False)

    def test_detail_pages_show_related_objects(self) -> None:
        response = self.client.get(
            reverse("equipment:detail", args=[self.equipment.id])
        )
        self.assertContains(response, "Проектор")
        response = self.client.get(
            reverse("bookings:detail", args=[self.booking.id])
        )
        self.assertContains(response, "Иван")
        self.assertContains(response, "Проектор")
        self.assertContains(response, "750.00")

    def test_equipment_availability_query(self) -> None:
        url = reverse("equipment:detail", args=[self.equipment.id])
        response = self.client.get(
            url,
            {
                "start": "2026-10-15T12:00",
                "end": "2026-10-15T13:00",
            },
        )
        self.assertContains(response, "Доступно")
        response = self.client.get(
            url,
            {
                "start": "2026-10-15T11:00",
                "end": "2026-10-15T13:00",
            },
        )
        self.assertContains(response, "Занято или неисправно")

    def test_missing_objects_return_404(self) -> None:
        self.assertEqual(
            self.client.get(
                reverse("equipment:detail", args=[999])
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.get(
                reverse("bookings:detail", args=[999])
            ).status_code,
            404,
        )

    @override_settings(DEBUG=False, ALLOWED_HOSTS=["testserver"])
    def test_unknown_url_uses_custom_404(self) -> None:
        response = self.client.get("/missing/")
        self.assertEqual(response.status_code, 404)
        self.assertContains(
            response, "404 — страница не найдена", status_code=404
        )

    def test_invalid_period_shows_error(self) -> None:
        url = reverse("equipment:detail", args=[self.equipment.id])
        response = self.client.get(
            url,
            {
                "start": "2026-10-15T14:00",
                "end": "2026-10-15T12:00",
            },
        )
        self.assertContains(response, "Конец периода должен быть позже начала")

    def test_every_sql_query_executes(self) -> None:
        parameters = {
            "equipment_search": ("Проектор", 300),
            "equipment_detail": (1,),
            "booking_detail": (1,),
            "available_equipment": (
                "2026-10-15T13:00:00.000000",
                "2026-10-15T12:00:00.000000",
            ),
            "popular_equipment": (0,),
        }
        with get_connection(self.database) as conn:
            self.assertGreaterEqual(len(QUERIES), 10)
            for name, query in QUERIES.items():
                with self.subTest(query=name):
                    conn.execute(query, parameters.get(name, ())).fetchall()

    def test_orm_is_source_of_web_data(self) -> None:
        # Меняем базу без изменения JSON: сайт должен показать новое имя.
        with get_connection(self.database) as conn:
            conn.execute(
                "UPDATE equipment SET name = ? WHERE id = ?",
                ("Камера из SQLite", 1),
            )
            conn.commit()
        response = self.client.get(reverse("equipment:list"))
        ORMEquipment.objects.filter(pk=1).update(name="Камера из ORM")
        response = self.client.get(reverse("equipment:list"))
        self.assertContains(response, "Камера из ORM")
        self.assertNotContains(response, "Проектор")

    def test_search_and_parameter_injection(self) -> None:
        url = reverse("equipment:list")
        response = self.client.get(url, {"q": "ПРОЕКТОР", "max_rate": "250"})
        self.assertContains(response, "Проектор")
        response = self.client.get(url, {"max_rate": "249"})
        self.assertContains(response, "Оборудование пока не добавлено")
        response = self.client.get(url, {"q": "' OR 1=1 --"})
        self.assertContains(response, "Оборудование пока не добавлено")
        for value in ("abc", "-1", "NaN", "Infinity"):
            response = self.client.get(url, {"max_rate": value})
            self.assertContains(response, "Укажите неотрицательный")

    def test_available_date_and_period_boundaries(self) -> None:
        url = reverse("equipment:available")
        response = self.client.get(url, {"date": "2026-10-15"})
        self.assertEqual(len(response.context["equipment"]), 0)
        for start, count in (("11:59:59.999999", 0), ("12:00:00", 1)):
            response = self.client.get(
                url,
                {
                    "start": "2026-10-15T" + start,
                    "end": "2026-10-15T13:00:00",
                },
            )
            self.assertEqual(len(response.context["equipment"]), count)
        response = self.client.get(url, {"date": "2026-10-16"})
        self.assertEqual(len(response.context["equipment"]), 1)

    def test_invalid_search_periods(self) -> None:
        for values in (
            {"date": "bad"},
            {"start": "bad"},
            {"date": "9999-12-31"},
            {"start": "2026-10-15T14:00", "end": "2026-10-15T12:00"},
        ):
            response = self.client.get(reverse("equipment:available"), values)
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.context["error"])
            self.assertIsNone(response.context["equipment"])

    def test_cancelled_booking_does_not_block_equipment(self) -> None:
        with get_connection(self.database) as conn:
            conn.execute("UPDATE bookings SET is_cancelled = 1 WHERE id = 1")
            ORMBooking.objects.filter(pk=1).update(status="cancelled")
            conn.commit()
        response = self.client.get(
            reverse("equipment:available"),
            {
                "date": "2026-10-15",
            },
        )
        self.assertEqual(len(response.context["equipment"]), 1)
        response = self.client.get(
            reverse("bookings:list"),
            {
                "status": "active",
            },
        )
        self.assertContains(response, "Бронирований пока нет")
        response = self.client.get(reverse("bookings:detail", args=[1]))
        self.assertContains(response, "Отменено")

    def test_broken_equipment_is_excluded(self) -> None:
        with get_connection(self.database) as conn:
            conn.execute("UPDATE equipment SET is_working = 0")
            ORMEquipment.objects.update(is_working=False)
            conn.commit()
        response = self.client.get(
            reverse("equipment:available"),
            {
                "date": "2026-10-16",
            },
        )
        self.assertEqual(len(response.context["equipment"]), 0)

    def test_statistics_includes_zero_counts_and_having(self) -> None:
        ORMEquipment.objects.create(pk=2, name="Камера", hourly_rate="400")
        with get_connection(self.database) as conn:
            conn.execute(
                "INSERT INTO equipment VALUES (?, ?, ?, ?)",
                (2, "Камера", "400.00", 1),
            )
            conn.commit()
        response = self.client.get(reverse("bookings:statistics"))
        self.assertEqual(response.context["booking_totals"]["total"], 1)
        self.assertEqual(
            [
                r.bookings_count
                for r in response.context["equipment_statistics"]
            ],
            [1, 0],
        )
        self.assertEqual(len(response.context["popular_equipment"]), 1)
        response = self.client.get(
            reverse("bookings:statistics"),
            {
                "minimum": "1",
            },
        )
        self.assertEqual(len(response.context["popular_equipment"]), 0)
        response = self.client.get(
            reverse("bookings:statistics"),
            {
                "minimum": "bad",
            },
        )
        self.assertContains(response, "Укажите целое")

    def test_empty_database_pages(self) -> None:
        ORMBooking.objects.all().delete()
        ORMEquipment.objects.all().delete()
        ServiceUser.objects.all().delete()
        with get_connection(self.database) as conn:
            conn.execute("DELETE FROM bookings")
            conn.execute("DELETE FROM equipment")
            conn.execute("DELETE FROM users")
            conn.commit()
        for name in ("equipment:list", "bookings:list", "bookings:statistics"):
            response = self.client.get(reverse(name))
            self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["booking_totals"]["total"], 0)

    @override_settings(DEBUG=False)
    def test_missing_objects_use_custom_template(self) -> None:
        for name in ("equipment:detail", "bookings:detail"):
            response = self.client.get(reverse(name, args=[999]))
            self.assertTemplateUsed(response, "404.html")

    def test_templates_escape_data(self) -> None:
        ORMEquipment.objects.update(name='<script>alert("test")</script>')
        with get_connection(self.database) as conn:
            conn.execute(
                "UPDATE equipment SET name = ?",
                ('<script>alert("test")</script>',),
            )
            conn.commit()
        response = self.client.get(reverse("equipment:list"))
        self.assertContains(response, "&lt;script&gt;")
        self.assertNotContains(response, '<script>alert("test")</script>')
