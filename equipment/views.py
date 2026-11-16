from datetime import date, datetime, time, timedelta
from decimal import Decimal

from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.contrib.admin.views.decorators import staff_member_required
from django.views.decorators.http import require_http_methods
from equipment.forms import EquipmentImageForm
from django.utils import timezone

from core.models import Period
from equipment.models import Equipment
from equipment.queries import available_equipment as orm_available
from core.web import paginate


def default_period() -> Period:
    now = timezone.localtime().replace(tzinfo=None, second=0, microsecond=0)
    return Period(now, now + timedelta(hours=1))


def available_equipment(period: Period):
    return orm_available(
        timezone.make_aware(period.start), timezone.make_aware(period.end)
    )


def equipment_list(request: HttpRequest) -> HttpResponse:
    query = request.GET.get("q", "").strip()
    max_rate = request.GET.get("max_rate", "").strip()
    error = ""
    equipment = Equipment.objects.all()
    if query or max_rate:
        try:
            rate = Decimal(max_rate) if max_rate else Decimal("99999999.99")
            if (
                not rate.is_finite()
                or rate < 0
                or rate > Decimal("99999999.99")
            ):
                raise ValueError
        except (ValueError, ArithmeticError):
            error = "Укажите неотрицательный конечный тариф."
        else:
            equipment = equipment.filter(
                name__icontains=query, hourly_rate__lte=rate
            )
    ordering = {"name": "name", "rate": "hourly_rate", "-rate": "-hourly_rate"}
    sort = request.GET.get("sort", "name")
    equipment = equipment.order_by(ordering.get(sort, "name"), "pk")
    context = paginate(request, equipment)
    return render(
        request,
        "equipment/list.html",
        {
            **context,
            "title": "Оборудование",
            "equipment": context["page_obj"],
            "available_count": available_equipment(default_period()).count(),
            "query": query,
            "max_rate": max_rate,
            "sort": sort,
            "error": error,
        },
    )


def equipment_detail(
    request: HttpRequest,
    equipment_id=None,
    slug=None,
) -> HttpResponse:
    item = get_object_or_404(
        Equipment,
        **({"slug": slug} if slug is not None else {"pk": equipment_id}),
    )
    equipment_id = item.pk
    period = default_period()
    error = ""
    start_value = request.GET.get("start", "")
    end_value = request.GET.get("end", "")
    if start_value or end_value:
        try:
            if not start_value or not end_value:
                raise ValueError("Заполните начало и конец периода.")
            period = Period(
                local_datetime(start_value), local_datetime(end_value)
            )
        except ValueError as exc:
            error = str(exc)
    return render(
        request,
        "equipment/detail.html",
        {
            "title": item.name,
            "item": item,
            "period": period,
            "available": any(
                row.pk == equipment_id for row in available_equipment(period)
            ),
            "cost": period.billable_hours * Decimal(item.hourly_rate),
            "error": error,
            "start_value": start_value,
            "end_value": end_value,
        },
    )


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
                period = Period(local_datetime(start), local_datetime(end))
            items = available_equipment(period)
        except (ValueError, OverflowError) as exc:
            error = str(exc)
    return render(
        request,
        "equipment/available.html",
        {
            "title": "Свободное оборудование",
            "equipment": items,
            "selected_date": selected_date,
            "start_value": start,
            "end_value": end,
            "error": error,
        },
    )


def local_datetime(value):
    parsed = datetime.fromisoformat(value)
    if timezone.is_aware(parsed):
        parsed = timezone.localtime(parsed).replace(tzinfo=None)
    return parsed


@staff_member_required
@require_http_methods(["GET", "POST"])
def equipment_image(request, equipment_id):
    item = get_object_or_404(Equipment, pk=equipment_id)
    form = EquipmentImageForm(
        request.POST if request.method == "POST" else None,
        request.FILES if request.method == "POST" else None,
        instance=item,
    )
    if request.method == "POST" and form.is_valid():
        form.save()
        return redirect(item)
    return render(
        request,
        "equipment/image_form.html",
        {
            "title": f"Изображение — {item.name}",
            "form": form,
        },
    )
