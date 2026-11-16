from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from django.utils.dateparse import parse_date

from bookings.models import Booking, ServiceUser
from core.web import paginate
from equipment.queries import (
    equipment_statistics,
    equipment_totals,
    user_statistics,
)


def booking_list(request):
    bookings = Booking.objects.select_related("user", "equipment")
    error = ""
    if request.GET.get("status") == "active":
        bookings = bookings.exclude(is_cancelled=True)
    for key in ("equipment", "user"):
        value = request.GET.get(key, "")
        if value:
            try:
                pk = int(value)
                if not 0 < pk <= 2147483647:
                    raise ValueError
                bookings = bookings.filter(**{key + "_id": pk})
            except ValueError:
                error = "Некорректный идентификатор."
    date = request.GET.get("date", "")
    if date:
        try:
            day = parse_date(date)
            if day is None:
                raise ValueError
            bookings = bookings.filter(start__date=day)
        except ValueError:
            error = "Некорректная дата."
    query = request.GET.get("q", "").strip()
    if query:
        bookings = bookings.filter(
            Q(user__name__icontains=query)
            | Q(equipment__name__icontains=query)
        )
    ordering = {
        "date": "start",
        "-date": "-start",
        "equipment": "equipment__name",
        "user": "user__name",
    }
    sort = request.GET.get("sort", "-date")
    bookings = bookings.order_by(ordering.get(sort, "-start"), "pk")
    context = paginate(request, bookings)
    return render(
        request,
        "bookings/list.html",
        {
            **context,
            "bookings": context["page_obj"],
            "title": "Бронирования",
            "active_only": request.GET.get("status") == "active",
            "error": error,
        },
    )


def booking_detail(request, booking_id):
    booking = get_object_or_404(
        Booking.objects.select_related("user", "equipment"),
        pk=booking_id,
    )
    return render(
        request,
        "bookings/detail.html",
        {
            "title": f"Бронирование №{booking_id}",
            "booking": booking,
            "period": f"{timezone.localtime(booking.start):%d.%m.%Y %H:%M} — "
            f"{timezone.localtime(booking.end):%d.%m.%Y %H:%M}",
            "cost": booking.cost,
        },
    )


def statistics(request):
    error = ""
    try:
        minimum = int(request.GET.get("minimum", "0"))
        if not 0 <= minimum <= 2147483647:
            raise ValueError
    except ValueError:
        minimum = 0
        error = "Укажите целое неотрицательное число до 2147483647."
    return render(
        request,
        "bookings/statistics.html",
        {
            "title": "Статистика",
            "error": error,
            "minimum": minimum,
            "booking_totals": Booking.objects.aggregate(
                total=Count("pk"),
                active=Count("pk", filter=Q(is_cancelled=False)),
                cancelled=Count("pk", filter=Q(is_cancelled=True)),
            ),
            "equipment_totals": equipment_totals(),
            "equipment_statistics": equipment_statistics(),
            "user_statistics": user_statistics(),
            "popular_equipment": equipment_statistics().filter(
                bookings_count__gt=minimum,
            ),
            "users": ServiceUser.objects.values(
                "id", "name", "email", "is_active"
            ),
        },
    )
