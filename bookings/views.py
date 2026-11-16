from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.db import transaction
from django.http import HttpResponseForbidden
from django.views.decorators.http import require_http_methods, require_POST
from bookings.forms import BookingFilterForm, BookingForm
from equipment.models import Equipment
from django.utils import timezone

from bookings.models import Booking, ServiceUser
from core.web import paginate
from equipment.queries import (
    equipment_statistics,
    equipment_totals,
    user_statistics,
)


def booking_list(request):
    bookings = Booking.objects.with_related()
    form = BookingFilterForm(request.GET or None)
    if form.is_bound:
        if form.is_valid():
            data = form.cleaned_data
            if data.get("status"):
                bookings = bookings.filter(status=data["status"])
            if data.get("equipment"):
                bookings = bookings.filter(equipment=data["equipment"])
            if data.get("user"):
                bookings = bookings.filter(user=data["user"])
            if data.get("date"):
                bookings = bookings.on_date(data["date"])
            if data.get("q"):
                bookings = bookings.filter(
                    Q(user__name__icontains=data["q"])
                    | Q(equipment__name__icontains=data["q"])
                )
            ordering = {
                "date": "start",
                "-date": "-start",
                "equipment": "equipment__name",
                "user": "user__name",
            }
            bookings = bookings.order_by(
                ordering.get(data.get("sort"), "-start"),
                "pk",
            )
        else:
            bookings = bookings.none()
    context = paginate(request, bookings)
    return render(
        request,
        "bookings/list.html",
        {
            **context,
            "bookings": context["page_obj"],
            "title": "Бронирования",
            "form": form,
            "active_only": request.GET.get("status") == "active",
        },
    )


def booking_detail(request, booking_id):
    booking = get_object_or_404(
        Booking.objects.with_related(),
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
                active=Count("pk", filter=Q(status="active")),
                cancelled=Count("pk", filter=Q(status="cancelled")),
                completed=Count("pk", filter=Q(status="completed")),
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


@require_http_methods(["GET", "POST"])
def booking_create(request):
    if request.method == "POST":
        with transaction.atomic():
            # Serialize competing writes for the selected item on PostgreSQL.
            # SQLite uses its database write lock.
            value = request.POST.get("equipment", "")
            if value.isdigit() and len(value) <= 10:
                Equipment.objects.select_for_update().filter(
                    pk=int(value)
                ).first()
            form = BookingForm(request.POST)
            if form.is_valid():
                booking = form.save()
                return redirect(booking)
    else:
        form = BookingForm()
    return render(
        request,
        "bookings/form.html",
        {
            "title": "Создать бронирование",
            "form": form,
        },
    )


@require_http_methods(["GET", "POST"])
def booking_edit(request, booking_id):
    with transaction.atomic():
        booking = get_object_or_404(
            Booking.objects.select_for_update(), pk=booking_id
        )
        if booking.status != Booking.Status.ACTIVE:
            return HttpResponseForbidden(
                "Изменять можно только подтверждённую бронь."
            )
        if request.method == "POST":
            value = request.POST.get("equipment", "")
            if value.isdigit() and len(value) <= 10:
                Equipment.objects.select_for_update().filter(
                    pk=int(value)
                ).first()
            form = BookingForm(request.POST, instance=booking)
            if form.is_valid():
                return redirect(form.save())
        else:
            form = BookingForm(instance=booking)
    return render(
        request,
        "bookings/form.html",
        {
            "title": f"Редактировать бронирование №{booking.pk}",
            "form": form,
        },
    )


@require_POST
def booking_cancel(request, booking_id):
    with transaction.atomic():
        booking = get_object_or_404(
            Booking.objects.select_for_update(), pk=booking_id
        )
        booking.cancel()
    return redirect(booking)
