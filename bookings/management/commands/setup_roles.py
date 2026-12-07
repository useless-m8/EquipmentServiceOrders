from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand
from django.db import transaction


class Command(BaseCommand):
    help = "Создать группу менеджеров без назначения пользователей."

    @transaction.atomic
    def handle(self, *args, **options):
        group, _ = Group.objects.get_or_create(name="Менеджеры бронирований")
        permissions = Permission.objects.filter(
            content_type__app_label="bookings",
            content_type__model="booking",
            codename__in=["view_booking", "change_booking", "cancel_booking"],
        )
        group.permissions.add(*permissions)
        self.stdout.write("Группа менеджеров настроена.")
