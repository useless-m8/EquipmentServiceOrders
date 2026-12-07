"""Add repeatable demonstration data without replacing existing records."""

from datetime import datetime, time, timedelta
import json
from pathlib import Path
import secrets
import sqlite3

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.utils import timezone

from bookings.models import Booking
from equipment.models import Equipment
from users.services import service_user_for


EQUIPMENT = [
    ("camera-sony", "Камера Sony Alpha A6400", 450, True),
    ("camera-nikon", "Фотоаппарат Nikon D5600", 350, True),
    ("projector-benq", "Проектор BenQ MW550", 300, True),
    ("laptop-asus", "Ноутбук ASUS VivoBook 15", 200, True),
    ("laptop-apple", "Ноутбук Apple MacBook Air M1", 500, True),
    ("microphone-rode", "Микрофон Rode NT-USB", 120, True),
    ("microphone-shure", "Микрофон Shure SM58", 80, True),
    ("tripod", "Штатив Manfrotto Compact", 50, True),
    ("light-godox", "Светодиодный свет Godox SL60W", 180, True),
    ("tablet-wacom", "Графический планшет Wacom Intuos", 150, True),
    ("vr-meta", "VR-шлем Meta Quest 2", 400, True),
    ("speaker-jbl", "Акустическая система JBL EON", 250, True),
    ("recorder-zoom", "Аудиорекордер Zoom H1n", 100, True),
    ("printer-ender", "3D-принтер Creality Ender 3", 300, False),
    ("drone-dji", "Квадрокоптер DJI Mini 2", 600, False),
]


class Command(BaseCommand):
    help = "Добавить технику, демоаккаунты и брони с резервной копией."

    def add_arguments(self, parser):
        parser.add_argument(
            "--password", help="Пароль новых демоаккаунтов. Иначе случайный."
        )

    def handle(self, *args, **options):
        if connection.vendor != "sqlite":
            raise CommandError("Команда рассчитана на локальную SQLite-базу.")
        directory = Path(settings.BASE_DIR) / ".tmp" / "demo-data"
        directory.mkdir(parents=True, exist_ok=True)
        # A separate manifest belongs to each database file.
        import hashlib

        identity = hashlib.sha256(
            str(connection.settings_dict["NAME"]).encode()
        ).hexdigest()[:12]
        manifest_path = directory / f"manifest-{identity}.json"
        manifest = (
            json.loads(manifest_path.read_text(encoding="utf-8"))
            if manifest_path.exists() else {"accounts": {}, "bookings": {}}
        )
        password = options["password"] or secrets.token_urlsafe(12)
        backup = directory / (
            timezone.now().strftime("before-seed-%Y%m%d-%H%M%S-%f")
            + ".sqlite3"
        )
        connection.ensure_connection()
        with sqlite3.connect(backup) as destination:
            connection.connection.backup(destination)

        with transaction.atomic():
            accounts, credentials = self.create_accounts(manifest, password)
            items = []
            added_equipment = 0
            for key, name, rate, working in EQUIPMENT:
                item, created = Equipment.objects.get_or_create(
                    slug=f"demo-{key}",
                    defaults={"name": name, "hourly_rate": rate,
                              "is_working": working},
                )
                items.append(item)
                added_equipment += created
            working = [item for item in items if item.is_working]
            added_bookings = self.create_bookings(
                manifest, accounts, working
            )

        # The manifest also makes repeated runs preserve edits made in a demo.
        temporary = manifest_path.with_suffix(".tmp")
        temporary.write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        temporary.replace(manifest_path)
        self.stdout.write(f"Резервная копия: {backup}")
        self.stdout.write(
            f"Добавлено: техники {added_equipment}, "
            f"броней {added_bookings}, аккаунтов {len(credentials)}."
        )
        for username in credentials:
            self.stdout.write(f"Демоаккаунт: {username}; пароль: {password}")
        self.stdout.write(
            "Имеющиеся пароли и записи сохранены. "
            "Повторный запуск не сбрасывает изменения демоброней."
        )

    def create_accounts(self, manifest, password):
        User = get_user_model()
        accounts, credentials = [], []
        for username, name, staff in [
            ("demo_egor", "Егор Нестеров", False),
            ("demo_anna", "Анна Соколова", False),
            ("demo_manager", "Мария Кузнецова", True),
        ]:
            account, created = User.objects.get_or_create(
                username=username,
                defaults={"first_name": name,
                          "email": f"{username}@example.com",
                          "is_staff": staff},
            )
            if created:
                account.set_password(password)
                account.save(update_fields=["password"])
                credentials.append(username)
            elif manifest["accounts"].get(username) != account.pk:
                raise CommandError(
                    f"Логин {username} занят: чужой аккаунт не изменён."
                )
            manifest["accounts"][username] = account.pk
            service_user_for(account)
            accounts.append(account)
        call_command("setup_roles", stdout=self.stdout)
        accounts[2].groups.add(
            Group.objects.get(name="Менеджеры бронирований")
        )
        # Add records for the existing administrator without changing access.
        admin = User.objects.filter(is_superuser=True).order_by("pk").first()
        if admin:
            accounts.append(admin)
        return accounts, credentials

    def create_bookings(self, manifest, accounts, items):
        day = timezone.localdate()
        added = 0
        for owner_index, owner in enumerate(accounts):
            profile = service_user_for(owner)
            for index in range([14, 12, 8, 6][owner_index]):
                item = items[(index * 3 + owner_index) % len(items)]
                start = timezone.make_aware(datetime.combine(
                    day + timedelta(days=1 + index // 3),
                    time(9 + owner_index * 2),
                ))
                added += self.add_booking(
                    manifest, f"{owner.username}:active:{index}",
                    owner, profile, item, start,
                    60 + (index % 4) * 30, Booking.Status.ACTIVE,
                )
            for index in range(3):
                start = timezone.make_aware(datetime.combine(
                    day - timedelta(days=3 + owner_index + index * 3),
                    time(10 + owner_index),
                ))
                added += self.add_booking(
                    manifest, f"{owner.username}:completed:{index}",
                    owner, profile, items[(index + owner_index) % len(items)],
                    start, 90 + index * 30, Booking.Status.COMPLETED,
                )
            for index in range(2):
                start = timezone.make_aware(datetime.combine(
                    day + timedelta(days=7 + index), time(12 + owner_index),
                ))
                added += self.add_booking(
                    manifest, f"{owner.username}:cancelled:{index}",
                    owner, profile, items[(index + owner_index) % len(items)],
                    start, 120, Booking.Status.CANCELLED,
                )
        # One current booking makes the availability check useful immediately.
        owner = accounts[0]
        start = timezone.localtime().replace(minute=0, second=0, microsecond=0)
        added += self.add_booking(
            manifest, "live-booking", owner, service_user_for(owner),
            items[0], start, 120, Booking.Status.ACTIVE,
        )
        return added

    def add_booking(
        self, manifest, key, owner, profile, item, start, minutes, status,
    ):
        existing_id = manifest["bookings"].get(key)
        if existing_id and Booking.objects.filter(pk=existing_id).exists():
            return 0
        end = start + timedelta(minutes=minutes)
        if status == Booking.Status.ACTIVE:
            # Keep custom existing reservations and find another free slot.
            while Booking.objects.overlapping(start, end).filter(
                equipment=item
            ).exists():
                start += timedelta(hours=3)
                end = start + timedelta(minutes=minutes)
        booking = Booking(
            owner=owner, user=profile, equipment=item, start=start, end=end,
            hourly_rate=item.hourly_rate, status=status,
        )
        booking.full_clean()
        booking.save()
        manifest["bookings"][key] = booking.pk
        return 1
