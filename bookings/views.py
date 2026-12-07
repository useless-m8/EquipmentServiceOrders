from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.db import transaction
from django.core.exceptions import PermissionDenied
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from core.web import DataMixin
from bookings.forms import BookingFilterForm, BookingForm
from equipment.models import Equipment
from django.utils import timezone

from bookings.models import Booking, ServiceUser
from equipment.queries import (
    equipment_statistics,
    equipment_totals,
    user_statistics,
)


class BookingAccessMixin(LoginRequiredMixin):
    access_permission = "bookings.view_booking"

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.request.user.has_perm(self.access_permission):
            return queryset
        return queryset.filter(owner=self.request.user)


class BookingListView(BookingAccessMixin, DataMixin, ListView):
    model = Booking
    template_name = "bookings/list.html"
    context_object_name = "bookings"
    title_page = "Бронирования"
    allow_empty = True
    sort_fields = {
        "date": "start", "-date": "-start",
        "equipment": "equipment__name",
    }

    def get_queryset(self):
        bookings = super().get_queryset().with_related()
        self.form = BookingFilterForm(
            self.request.GET or None, initial={"status": "active"}
        )
        if "status" not in self.request.GET:
            bookings = bookings.active()
        if self.form.is_bound:
            if not self.form.is_valid():
                return bookings.none()
            data = self.form.cleaned_data
            for key in ("status", "equipment"):
                if data.get(key):
                    bookings = bookings.filter(**{key: data[key]})
            if data.get("date"):
                bookings = bookings.on_date(data["date"])
            if data.get("q"):
                bookings = bookings.filter(
                    Q(user__name__icontains=data["q"])
                    | Q(equipment__name__icontains=data["q"])
                )
            bookings = bookings.order_by(
                self.sort_fields.get(data.get("sort"), "-start"), "pk"
            )
        return bookings

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            form=self.form,
            active_only=self.request.GET.get("status", "active") == "active",
            active_count=self.object_list.active().count(),
        )
        return context


class BookingDetailView(BookingAccessMixin, DataMixin, DetailView):
    queryset = Booking.objects.with_related()
    pk_url_kwarg = "booking_id"
    template_name = "bookings/detail.html"
    context_object_name = "booking"

    def get_context_data(self, **kwargs):
        booking = self.object
        context = super().get_context_data(**kwargs)
        context.update(
            title=f"Бронирование №{booking.pk}",
            period=f"{timezone.localtime(booking.start):%d.%m.%Y %H:%M} — "
            f"{timezone.localtime(booking.end):%d.%m.%Y %H:%M}",
            cost=booking.cost,
        )
        return context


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


class BookingFormMixin(LoginRequiredMixin, DataMixin):
    model = Booking
    form_class = BookingForm
    template_name = "bookings/form.html"
    http_method_names = ["get", "post", "head", "options"]

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["account"] = (
            self.object.owner if getattr(self, "object", None)
            else self.request.user
        )
        return kwargs

    def post(self, request, *args, **kwargs):
        with transaction.atomic():
            value = request.POST.get("equipment", "")
            if value.isdigit() and len(value) <= 10:
                Equipment.objects.select_for_update().filter(
                    pk=int(value)
                ).first()
            return super().post(request, *args, **kwargs)


class BookingCreateView(BookingFormMixin, CreateView):
    title_page = "Создать бронирование"


class BookingUpdateView(BookingAccessMixin, BookingFormMixin, UpdateView):
    access_permission = "bookings.change_booking"
    pk_url_kwarg = "booking_id"
    title_page = "Редактировать бронирование"

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.request.method == "POST":
            queryset = queryset.select_for_update()
        return queryset

    def get_object(self, queryset=None):
        booking = super().get_object(queryset)
        if booking.status != Booking.Status.ACTIVE:
            raise PermissionDenied(
                "Изменять можно только подтверждённую бронь."
            )
        return booking


@login_required
@require_POST
def booking_cancel(request, booking_id):
    with transaction.atomic():
        queryset = Booking.objects.select_for_update()
        if not request.user.has_perm("bookings.cancel_booking"):
            queryset = queryset.filter(owner=request.user)
        booking = get_object_or_404(queryset, pk=booking_id)
        booking.cancel()
    return redirect(booking)
