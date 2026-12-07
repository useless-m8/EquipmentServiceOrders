from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.contrib.auth.tokens import default_token_generator
from django.core.management import call_command
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from bookings.models import Booking
from equipment.models import Equipment
from users.services import service_user_for


@override_settings(PASSWORD_HASHERS=[
    "django.contrib.auth.hashers.MD5PasswordHasher"
])
class AccountTests(TestCase):
    def setUp(self):
        self.password = "Strong-Lab-Password-429!"
        self.a = get_user_model().objects.create_user(
            "alice", email="a@example.com", first_name="Анна",
            password=self.password,
        )
        self.b = get_user_model().objects.create_user(
            "bob", email="b@example.com", password=self.password
        )
        self.item = Equipment.objects.create(name="Камера", hourly_rate=250)
        self.start = (timezone.now() + timedelta(days=5)).replace(
            second=0, microsecond=0
        )
        self.booking = Booking.objects.create(
            owner=self.a, user=service_user_for(self.a), equipment=self.item,
            start=self.start, end=self.start + timedelta(hours=1),
            hourly_rate=250,
        )
        self.data = {
            "equipment": self.item.pk,
            "start": timezone.localtime(
                self.start + timedelta(days=1)
            ).strftime("%Y-%m-%dT%H:%M"),
            "end": timezone.localtime(
                self.start + timedelta(days=1, hours=2)
            ).strftime("%Y-%m-%dT%H:%M"),
        }

    def test_registration_hash_and_done(self):
        data = {"username": "new-user", "first_name": "Студент",
                "email": "NEW@example.com", "password1": self.password,
                "password2": self.password}
        response = self.client.post(reverse("users:register"), data)
        self.assertRedirects(response, reverse("users:register_done"))
        account = get_user_model().objects.get(username="new-user")
        self.assertNotEqual(account.password, self.password)
        self.assertTrue(account.check_password(self.password))
        self.assertEqual(account.email, "new@example.com")
        self.assertEqual(account.service_profile.name, "Студент")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_registration_rejects_duplicate_and_weak_password(self):
        for email, password in [("A@example.com", self.password),
                                ("new@example.com", "123")]:
            response = self.client.post(reverse("users:register"), {
                "username": "new", "first_name": "Имя", "email": email,
                "password1": password, "password2": password,
            })
            self.assertTrue(response.context["form"].errors)
        self.assertEqual(get_user_model().objects.count(), 2)

    def test_login_next_logout_and_unsafe_redirect(self):
        response = self.client.post(reverse("users:login"), {
            "username": "alice", "password": "wrong",
        })
        self.assertTrue(response.context["form"].errors)
        response = self.client.post(reverse("users:login"), {
            "username": "alice", "password": self.password,
            "next": "https://evil.example/",
        })
        self.assertRedirects(response, reverse("bookings:list"))
        self.assertEqual(self.client.get(reverse("users:logout")).status_code,
                         405)
        self.assertRedirects(self.client.post(reverse("users:logout")),
                             reverse("homepage:index"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_anonymous_redirects_and_public_pages(self):
        for path in [reverse("bookings:list"), reverse("bookings:create"),
                     self.booking.get_absolute_url(),
                     reverse("bookings:edit", args=[self.booking.pk]),
                     reverse("users:profile")]:
            response = self.client.get(path)
            self.assertEqual(response.status_code, 302)
            self.assertIn("/users/login/?next=", response.url)
        response = self.client.post(
            reverse("bookings:cancel", args=[self.booking.pk])
        )
        self.assertEqual(response.status_code, 302)
        for name in (
            "homepage:index", "equipment:list", "bookings:statistics"
        ):
            self.assertEqual(self.client.get(reverse(name)).status_code, 200)

    def test_other_user_cannot_read_edit_or_cancel(self):
        self.client.force_login(self.b)
        for name, method in [("detail", "get"), ("edit", "get"),
                             ("edit", "post"), ("cancel", "post")]:
            response = getattr(self.client, method)(
                reverse("bookings:" + name, args=[self.booking.pk]), self.data
            )
            self.assertEqual(response.status_code, 404)
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, Booking.Status.ACTIVE)
        response = self.client.get(reverse("bookings:list"),
                                   {"user": self.a.pk, "status": ""})
        self.assertFalse(response.context["bookings"])
        self.assertNotIn("user", response.context["form"].fields)

    def test_create_ignores_forged_owner_user_status_and_rate(self):
        self.client.force_login(self.b)
        response = self.client.post(reverse("bookings:create"), {
            **self.data, "owner": self.a.pk,
            "user": self.booking.user_id,
            "status": "completed", "hourly_rate": 0,
        })
        created = Booking.objects.exclude(pk=self.booking.pk).get()
        self.assertRedirects(response, created.get_absolute_url())
        self.assertEqual(created.owner, self.b)
        self.assertEqual(created.user.account, self.b)
        self.assertEqual(created.hourly_rate, 250)
        self.assertEqual(created.status, Booking.Status.ACTIVE)

    def test_profile_changes_own_fields_only(self):
        self.client.force_login(self.a)
        self.client.post(reverse("users:profile"), {
            "first_name": "Новое имя", "email": "changed@example.com",
            "username": "hacked", "is_staff": True, "pk": self.b.pk,
        })
        self.a.refresh_from_db()
        self.b.refresh_from_db()
        self.assertEqual(self.a.username, "alice")
        self.assertEqual(self.a.first_name, "Новое имя")
        self.assertFalse(self.a.is_staff)
        self.assertEqual(self.b.email, "b@example.com")
        self.assertEqual(self.a.service_profile.name, "Новое имя")
        response = self.client.post(reverse("users:profile"), {
            "first_name": "Имя", "email": "B@example.com",
        })
        self.assertIn("email", response.context["form"].errors)

    def test_password_change_keeps_session(self):
        self.client.force_login(self.a)
        new = "Changed-Password-349!"
        response = self.client.post(reverse("users:password_change"), {
            "old_password": self.password,
            "new_password1": new, "new_password2": new,
        })
        self.assertRedirects(response, reverse("users:password_change_done"))
        self.a.refresh_from_db()
        self.assertTrue(self.a.check_password(new))
        self.assertIn("_auth_user_id", self.client.session)

    def test_reset_file_backend_link_and_single_use_token(self):
        with TemporaryDirectory(dir=".tmp") as directory:
            with override_settings(
                EMAIL_BACKEND=(
                    "django.core.mail.backends.filebased.EmailBackend"
                ),
                EMAIL_FILE_PATH=directory,
            ):
                response = self.client.post(
                    reverse("users:password_reset"),
                    {"email": self.a.email},
                )
                self.assertRedirects(response,
                                     reverse("users:password_reset_done"))
                files = list(Path(directory).glob("*"))
                self.assertEqual(len(files), 1)
                self.assertIn("/users/reset/",
                              files[0].read_text(encoding="utf-8"))
                self.client.post(reverse("users:password_reset"),
                                 {"email": "missing@example.com"})
                self.assertEqual(
                    len(list(Path(directory).glob("*"))), 1
                )
        token = default_token_generator.make_token(self.a)
        path = reverse("users:password_reset_confirm", kwargs={
            "uidb64": urlsafe_base64_encode(force_bytes(self.a.pk)),
            "token": token,
        })
        response = self.client.get(path)
        self.assertEqual(response.status_code, 302)
        new = "Reset-Password-567!"
        response = self.client.post(response.url, {
            "new_password1": new, "new_password2": new,
        })
        self.assertRedirects(
            response, reverse("users:password_reset_complete")
        )
        self.a.refresh_from_db()
        self.assertTrue(self.a.check_password(new))
        self.assertFalse(default_token_generator.check_token(self.a, token))
        response = self.client.get(path, follow=True)
        self.assertFalse(response.context["validlink"])

    def test_group_and_individual_permissions_are_effective(self):
        call_command("setup_roles", verbosity=0)
        group = self.a.groups.model.objects.get(
            name="Менеджеры бронирований"
        )
        self.b.groups.add(group)
        self.client.force_login(self.b)
        self.assertEqual(self.client.get(
            self.booking.get_absolute_url()).status_code, 200)
        self.assertEqual(self.client.get(reverse(
            "bookings:edit", args=[self.booking.pk])).status_code, 200)
        self.assertTrue(self.client.get(reverse("bookings:list"))
                        .context["is_manager"])
        self.b.groups.clear()
        self.assertEqual(self.client.get(
            self.booking.get_absolute_url()).status_code, 404)
        permission = Permission.objects.get(
            content_type__app_label="bookings", codename="cancel_booking"
        )
        self.b.user_permissions.add(permission)
        self.assertEqual(self.client.post(reverse(
            "bookings:cancel", args=[self.booking.pk])).status_code, 302)
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, Booking.Status.CANCELLED)
        self.b.user_permissions.remove(permission)
        self.assertFalse(get_user_model().objects.get(pk=self.b.pk)
                         .has_perm("bookings.cancel_booking"))

    def test_logout_requires_csrf(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.a)
        self.assertEqual(client.post(reverse("users:logout")).status_code, 403)
