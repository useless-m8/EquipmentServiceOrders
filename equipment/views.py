from datetime import date, datetime, time, timedelta
from decimal import Decimal

from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import render
from django.utils import timezone

from core.models import Period
from db.database import fetch_all, fetch_one


def default_period() -> Period:
    now = timezone.localtime().replace(tzinfo=None, second=0, microsecond=0)
    return Period(now, now + timedelta(hours=1))


def available_equipment(period: Period):
    return fetch_all("available_equipment", (
        period.end.isoformat(timespec="microseconds"),
        period.start.isoformat(timespec="microseconds"),
    ))


def equipment_list(request: HttpRequest) -> HttpResponse:
    query = request.GET.get("q", "").strip()
    max_rate = request.GET.get("max_rate", "").strip()
    error = ""
    equipment = fetch_all("equipment_list")
    if query or max_rate:
        try:
            rate = Decimal(max_rate) if max_rate else Decimal("1e100")
            if not rate.is_finite() or rate < 0:
                raise ValueError
        except (ValueError, ArithmeticError):
            error = "Укажите неотрицательный конечный тариф."
        else:
            equipment = fetch_all("equipment_search", (query, float(rate)))
    return render(request, "equipment/list.html", {
        "title": "Оборудование", "equipment": equipment,
        "available_count": len(available_equipment(default_period())),
        "query": query, "max_rate": max_rate, "error": error,
    })


def equipment_detail(
    request: HttpRequest, equipment_id: int,
) -> HttpResponse:
    item = fetch_one("equipment_detail", (equipment_id,))
    if item is None:
        raise Http404("Оборудование не найдено.")
    period = default_period()
    error = ""
    start_value = request.GET.get("start", "")
    end_value = request.GET.get("end", "")
    if start_value or end_value:
        try:
            if not start_value or not end_value:
                raise ValueError("Заполните начало и конец периода.")
            period = Period(datetime.fromisoformat(start_value),
                            datetime.fromisoformat(end_value))
        except ValueError as exc:
            error = str(exc)
    return render(request, "equipment/detail.html", {
        "title": item["name"], "item": item, "period": period,
        "available": any(row["id"] == equipment_id
                         for row in available_equipment(period)),
        "cost": period.billable_hours * Decimal(item["hourly_rate"]),
        "error": error, "start_value": start_value, "end_value": end_value,
    })


def equipment_available(request: HttpRequest) -> HttpResponse:
    selected_date = request.GET.get("date", "")
    start = request.GET.get("start", "")
    end = request.GET.get("end", "")
    items = None
    error = ""
    if selected_date or start or end:
        try:
            if selected_date:
                beginning = datetime.combine(
                    date.fromisoformat(selected_date), time.min
                )
                period = Period(beginning, beginning + timedelta(days=1))
            else:
                if not start or not end:
                    raise ValueError("Заполните начало и конец периода.")
                period = Period(datetime.fromisoformat(start),
                                datetime.fromisoformat(end))
            items = available_equipment(period)
        except (ValueError, OverflowError) as exc:
            error = str(exc)
    return render(request, "equipment/available.html", {
        "title": "Свободное оборудование", "equipment": items,
        "selected_date": selected_date, "start_value": start,
        "end_value": end, "error": error,
    })
