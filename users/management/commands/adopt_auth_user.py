from datetime import datetime
from pathlib import Path
import sqlite3

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.db.migrations.recorder import MigrationRecorder

from users.models import User


class Command(BaseCommand):
    help = "Сохранить прежние auth_user и зарегистрировать users.0001."

    def handle(self, *args, **options):
        if connection.vendor != "sqlite":
            raise CommandError("Команда переноса предназначена для SQLite.")
        tables = connection.introspection.table_names()
        if "auth_user" not in tables:
            self.stdout.write("Новая база: выполните обычную migrate.")
            return
        recorder = MigrationRecorder(connection)
        if ("users", "0001_initial") in recorder.applied_migrations():
            self.stdout.write("Пользовательская модель уже подключена.")
            return
        for table in ("auth_user_groups", "auth_user_user_permissions"):
            if table not in tables:
                raise CommandError(f"Отсутствует таблица {table}.")
        with connection.cursor() as cursor:
            columns = {
                col.name for col in connection.introspection
                .get_table_description(cursor, "auth_user")
            }
        if columns != {field.column for field in User._meta.local_fields}:
            raise CommandError("Схема auth_user отличается от users.User.")
        backup = Path(settings.BASE_DIR) / ".tmp" / "auth-backups"
        backup.mkdir(parents=True, exist_ok=True)
        target = backup / (datetime.now().strftime("%Y%m%d-%H%M%S-%f")
                           + ".sqlite3")
        connection.ensure_connection()
        with sqlite3.connect(target) as destination:
            connection.connection.backup(destination)
        # Only the migration state changes; auth tables stay byte-for-byte.
        recorder.record_applied("users", "0001_initial")
        self.stdout.write(f"Резервная копия: {target}")
        self.stdout.write("Схема и ID сохранены. Выполните migrate.")
