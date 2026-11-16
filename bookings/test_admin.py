from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from bookings.models import Booking, ServiceUser
from equipment.models import Equipment
from equipment.queries import available_equipment


class AdminAndStatusTests(TestCase):
    def setUp(self):
        self.user = ServiceUser.objects.create(
            name="Студент", email="s@test.ru"
        )
        self.item = Equipment.objects.create(
            name="Проектор Epson", hourly_rate=300
        )
        self.start = timezone.now() + timedelta(days=3)
        self.booking = Booking.objects.create(
            user=self.user,
            equipment=self.item,
            start=self.start,
            end=self.start + timedelta(hours=1),
            hourly_rate=300,
        )

    def test_slug_transliteration_duplicate_and_generated_field(self):
        self.item.refresh_from_db()
        self.assertTrue(self.item.is_premium)
        other = Equipment.objects.create(name=self.item.name, hourly_rate=299)
        self.assertNotEqual(self.item.slug, other.slug)
        self.assertTrue(self.item.slug.isascii())
        other.refresh_from_db()
        self.assertFalse(other.is_premium)
        self.assertEqual(
            self.client.get(self.item.get_absolute_url()).status_code, 200
        )

    def test_status_managers_availability_and_totals(self):
        self.assertEqual(Booking.objects.active().count(), 1)
        self.booking.status = Booking.Status.COMPLETED
        self.booking.save()
        self.assertEqual(Booking.objects.completed().count(), 1)
        self.assertTrue(
            available_equipment(self.start, self.booking.end).exists()
        )
        totals = self.client.get("/bookings/statistics/").context[
            "booking_totals"
        ]
        self.assertEqual(totals["active"], 0)
        self.assertEqual(totals["completed"], 1)

    def test_conflicting_model_rejected_and_self_excluded(self):
        self.booking.full_clean()
        other = Booking(
            user=self.user,
            equipment=self.item,
            start=self.start,
            end=self.booking.end,
            hourly_rate=300,
        )
        with self.assertRaises(ValidationError):
            other.full_clean()

    def test_admin_pages_search_filters_and_inlines(self):
        staff = get_user_model().objects.create_superuser(
            username="test-admin",
            email="admin@test.ru",
            password=None,
        )
        self.client.force_login(staff)
        for url in (
            "/admin/",
            "/admin/equipment/equipment/",
            "/admin/bookings/serviceuser/",
            "/admin/bookings/booking/",
            f"/admin/equipment/equipment/{self.item.pk}/change/",
            f"/admin/bookings/serviceuser/{self.user.pk}/change/",
        ):
            self.assertEqual(self.client.get(url).status_code, 200)
        response = self.client.get(
            "/admin/bookings/booking/",
            {
                "q": "ПРОЕКТОР",
                "status__exact": "active",
            },
        )
        self.assertContains(response, "Проектор Epson")

    def test_admin_requires_login(self):
        self.assertEqual(
            self.client.get("/admin/bookings/booking/").status_code, 302
        )
