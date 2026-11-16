"""ORM queries used by catalogue, availability and statistics pages."""

from django.db.models import Avg, Count, Exists, OuterRef, Q

from bookings.models import Booking, ServiceUser
from equipment.models import Equipment


def available_equipment(start, end):
    occupied = Booking.objects.filter(
        equipment_id=OuterRef("pk"),
        is_cancelled=False,
        start__lt=end,
        end__gt=start,
    )
    return (
        Equipment.objects.filter(is_working=True)
        .annotate(
            occupied=Exists(occupied),
        )
        .filter(occupied=False)
    )


def equipment_statistics():
    return Equipment.objects.annotate(
        bookings_count=Count(
            "bookings",
            filter=Q(bookings__is_cancelled=False),
        )
    ).order_by("-bookings_count", "pk")


def user_statistics():
    return (
        ServiceUser.objects.annotate(
            bookings_count=Count(
                "bookings",
                filter=Q(bookings__is_cancelled=False),
            )
        )
        .values("id", "name", "bookings_count")
        .order_by("name", "pk")
    )


def equipment_totals():
    return Equipment.objects.aggregate(
        total=Count("pk"),
        working=Count("pk", filter=Q(is_working=True)),
        average_rate=Avg("hourly_rate"),
    )
