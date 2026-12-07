from bookings.test_helpers import login_service_user
from datetime import timedelta
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.utils import timezone
from PIL import Image

from bookings.forms import BookingForm
from bookings.models import Booking, ServiceUser
from equipment.models import Equipment


class BookingFormsTests(TestCase):
    def setUp(self):
        self.user = ServiceUser.objects.create(name="Иван", email="i@test.ru")
        self.item = Equipment.objects.create(name="Проектор", hourly_rate=250)
        self.start = (timezone.now() + timedelta(days=5)).replace(
            second=0,
            microsecond=0,
        )
        self.data = {
            "user": self.user.pk,
            "equipment": self.item.pk,
            "start": timezone.localtime(self.start).strftime("%Y-%m-%dT%H:%M"),
            "end": timezone.localtime(
                self.start + timedelta(hours=2)
            ).strftime(
                "%Y-%m-%dT%H:%M",
            ),
        }

        self.account = login_service_user(self.client, self.user)

    def create_booking(self, **kwargs):
        return Booking.objects.create(
            user=self.user,
            owner=self.account,
            equipment=self.item,
            start=self.start,
            end=self.start + timedelta(hours=2),
            hourly_rate=250,
            **kwargs,
        )

    def test_create_get_post_redirect_and_saved_tariff(self):
        self.assertContains(
            self.client.get("/bookings/create/"), "csrfmiddlewaretoken"
        )
        response = self.client.post(
            "/bookings/create/",
            {
                **self.data,
                "status": "completed",
                "hourly_rate": "0",
            },
        )
        booking = Booking.objects.get()
        self.assertRedirects(response, booking.get_absolute_url())
        self.assertEqual(booking.hourly_rate, 250)
        self.assertEqual(booking.status, Booking.Status.ACTIVE)
        self.assertEqual(booking.cost, 500)

    def test_invalid_fields_and_past_date_preserve_input(self):
        for values in (
            {"start": "bad"},
            {"equipment": "999999"},
            {"start": "2020-01-01T10:00"},
        ):
            response = self.client.post(
                "/bookings/create/", {**self.data, **values}
            )
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.context["form"].errors)
            self.assertFalse(Booking.objects.exists())

    def test_reversed_period_and_conflict_errors(self):
        response = self.client.post(
            "/bookings/create/",
            {
                **self.data,
                "end": self.data["start"],
            },
        )
        self.assertIn("end", response.context["form"].errors)
        self.create_booking()
        response = self.client.post("/bookings/create/", self.data)
        self.assertTrue(response.context["form"].non_field_errors())
        self.assertEqual(Booking.objects.count(), 1)

    def test_edit_self_exclusion_and_saved_rate(self):
        booking = self.create_booking()
        self.item.hourly_rate = 999
        self.item.save()
        response = self.client.post(f"/bookings/{booking.pk}/edit/", self.data)
        self.assertRedirects(response, booking.get_absolute_url())
        booking.refresh_from_db()
        self.assertEqual(booking.hourly_rate, 250)

    def test_edit_to_conflicting_equipment_rejected(self):
        booking = self.create_booking()
        other = Equipment.objects.create(name="Камера", hourly_rate=500)
        Booking.objects.create(
            user=self.user,
            owner=self.account,
            equipment=other,
            start=self.start,
            end=booking.end,
            hourly_rate=500,
        )
        response = self.client.post(
            f"/bookings/{booking.pk}/edit/",
            {
                **self.data,
                "equipment": other.pk,
            },
        )
        self.assertTrue(response.context["form"].non_field_errors())
        booking.refresh_from_db()
        self.assertEqual(booking.equipment_id, self.item.pk)

    def test_adjacent_intervals_and_cancelled_do_not_block(self):
        booking = self.create_booking()
        later = {
            **self.data,
            "start": timezone.localtime(booking.end).strftime(
                "%Y-%m-%dT%H:%M"
            ),
            "end": timezone.localtime(
                booking.end + timedelta(hours=1)
            ).strftime(
                "%Y-%m-%dT%H:%M",
            ),
        }
        self.assertEqual(
            self.client.post("/bookings/create/", later).status_code, 302
        )
        booking.cancel()
        self.assertEqual(
            self.client.post("/bookings/create/", self.data).status_code, 302
        )

    def test_cancel_post_only_and_idempotent(self):
        booking = self.create_booking()
        url = f"/bookings/{booking.pk}/cancel/"
        self.assertEqual(self.client.get(url).status_code, 405)
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.ACTIVE)
        for _ in range(2):
            self.assertEqual(self.client.post(url).status_code, 302)
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.CANCELLED)
        self.assertEqual(Booking.objects.count(), 1)

    def test_csrf_enforced_for_all_mutations(self):
        booking = self.create_booking()
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.account)
        for url in (
            "/bookings/create/",
            f"/bookings/{booking.pk}/edit/",
            f"/bookings/{booking.pk}/cancel/",
        ):
            self.assertEqual(client.post(url, self.data).status_code, 403)
        response = client.get("/bookings/create/")
        token = response.cookies["csrftoken"].value
        booking.cancel()
        self.assertEqual(
            client.post(
                "/bookings/create/",
                {
                    **self.data,
                    "csrfmiddlewaretoken": token,
                },
            ).status_code,
            302,
        )

    def test_inactive_user_and_broken_equipment_rejected(self):
        self.item.is_working = False
        self.item.save()
        self.user.is_active = False
        self.user.save()
        form = BookingForm(self.data)
        self.assertFalse(form.is_valid())
        self.assertIn("equipment", form.errors)
        self.assertIn("user", form.errors)

    def test_missing_objects_and_closed_booking_edit(self):
        self.assertEqual(
            self.client.get("/bookings/9999/edit/").status_code, 404
        )
        self.assertEqual(
            self.client.post("/bookings/9999/cancel/").status_code, 404
        )
        booking = self.create_booking(status=Booking.Status.COMPLETED)
        self.assertEqual(
            self.client.post(
                f"/bookings/{booking.pk}/edit/", self.data
            ).status_code,
            403,
        )
        self.client.post(f"/bookings/{booking.pk}/cancel/")
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.COMPLETED)

    def test_filter_form_and_pagination(self):
        booking = self.create_booking()
        response = self.client.get(
            "/bookings/",
            {
                "equipment": self.item.pk,
                "user": self.user.pk,
                "status": "active",
                "date": timezone.localdate(self.start).isoformat(),
                "q": "ПРОЕКТОР",
                "sort": "equipment",
                "page": "bad",
            },
        )
        self.assertTrue(response.context["form"].is_valid())
        self.assertEqual(list(response.context["bookings"]), [booking])
        for data in (
            {"date": "bad"},
            {"equipment": "bad"},
            {"status": "bad"},
            {"sort": "bad"},
        ):
            response = self.client.get("/bookings/", data)
            self.assertTrue(response.context["form"].errors)
            self.assertFalse(response.context["bookings"])

    def test_image_upload_valid_invalid_and_staff_access(self):
        url = f"/equipment/{self.item.pk}/image/"
        self.assertEqual(self.client.get(url).status_code, 302)
        staff = get_user_model().objects.create_superuser(
            "staff", password=None
        )
        self.client.force_login(staff)
        with TemporaryDirectory(dir=".tmp") as directory:
            with override_settings(MEDIA_ROOT=directory):
                bad = SimpleUploadedFile(
                    "test.png", b"not an image", "image/png"
                )
                response = self.client.post(url, {"image": bad})
                self.assertTrue(response.context["form"].errors)
                stream = BytesIO()
                Image.new("RGB", (32, 32), "blue").save(stream, "PNG")
                upload = SimpleUploadedFile(
                    "test.png", stream.getvalue(), "image/png"
                )
                self.assertEqual(
                    self.client.post(url, {"image": upload}).status_code, 302
                )
                self.item.refresh_from_db()
                self.assertTrue(Path(self.item.image.path).is_file())
                self.assertContains(
                    self.client.get(self.item.get_absolute_url()),
                    self.item.image.url,
                )
