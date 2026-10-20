from datetime import datetime
from decimal import Decimal

from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import render

from core.models import Period
from db.database import fetch_all, fetch_one


def booking_list(request: HttpRequest) -> HttpResponse:
    active_only = request.GET.get("status") == "active"
    return render(request, "bookings/list.html", {
        "title": "Бронирования",
        "bookings": fetch_all("active_bookings" if active_only
                              else "bookings_list"),
        "active_only": active_only,
    })


def booking_detail(
    request: HttpRequest, booking_id: int,
) -> HttpResponse:
    booking = fetch_one("booking_detail", (booking_id,))
    if booking is None:
        raise Http404("Бронирование не найдено.")
    period = Period(datetime.fromisoformat(booking["start"]),
                    datetime.fromisoformat(booking["end"]))
    return render(request, "bookings/detail.html", {
        "title": f"Бронирование №{booking_id}", "booking": booking,
        "period": period,
        "cost": period.billable_hours * Decimal(booking["hourly_rate"]),
    })


def statistics(request: HttpRequest) -> HttpResponse:
    error = ""
    try:
        minimum = int(request.GET.get("minimum", "0"))
        if minimum < 0 or minimum > 2147483647:
            raise ValueError
    except ValueError:
        minimum = 0
        error = "Укажите целое неотрицательное число до 2147483647."
    return render(request, "bookings/statistics.html", {
        "title": "Статистика", "error": error, "minimum": minimum,
        "booking_totals": fetch_one("booking_totals"),
        "equipment_totals": fetch_one("equipment_totals"),
        "equipment_statistics": fetch_all("equipment_statistics"),
        "user_statistics": fetch_all("user_statistics"),
        "popular_equipment": fetch_all("popular_equipment", (minimum,)),
        "users": fetch_all("users_list"),
    })
