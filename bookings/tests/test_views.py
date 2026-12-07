from datetime import timedelta

import pytest
from django.urls import resolve, reverse

from bookings.models import Booking
from bookings.views import BookingDetailView
from users.services import service_user_for


@pytest.mark.parametrize("name", ["list", "create", "detail", "edit"])
def test_anonymous_redirects(client, booking, name):
    args = [booking.pk] if name in ("detail", "edit") else []
    response = client.get(reverse("bookings:" + name, args=args))
    assert response.status_code == 302
    assert response.url.startswith(reverse("users:login") + "?next=")


@pytest.mark.parametrize("name,method", [
    ("detail", "get"), ("edit", "get"), ("edit", "post"),
    ("cancel", "post"),
])
def test_foreign_object_rejected(client, other_user, booking, name, method):
    client.force_login(other_user)
    response = getattr(client, method)(
        reverse("bookings:" + name, args=[booking.pk])
    )
    assert response.status_code == 404
    booking.refresh_from_db()
    assert booking.status == Booking.Status.ACTIVE


def test_route_and_context(authenticated_client, booking):
    path = reverse("bookings:detail", args=[booking.pk])
    assert resolve(path).func.view_class is BookingDetailView
    response = authenticated_client.get(path)
    assert response.context["booking"] == booking
    assert response.context["cost"] == 500
    assert "Бронирование" in response.context["title"]
    assert "bookings/detail.html" in [t.name for t in response.templates]


def test_only_own_active_list_and_filters(
    authenticated_client, booking, other_user
):
    foreign = Booking.objects.create(
        owner=other_user, user=service_user_for(other_user),
        equipment=booking.equipment,
        start=booking.start + timedelta(days=2),
        end=booking.end + timedelta(days=2), hourly_rate=250,
    )
    path = reverse("bookings:list")
    response = authenticated_client.get(path, {"user": other_user.pk})
    assert list(response.context["bookings"]) == [booking]
    assert foreign not in response.context["bookings"]
    assert "user" not in response.context["form"].fields
    booking.cancel()
    assert not authenticated_client.get(path).context["bookings"]
    response = authenticated_client.get(path, {"status": "cancelled"})
    assert list(response.context["bookings"]) == [booking]


def test_owner_is_assigned_by_server(
    authenticated_client, user, other_user, booking_data
):
    response = authenticated_client.post(reverse("bookings:create"), {
        **booking_data, "owner": other_user.pk, "user": other_user.pk,
        "hourly_rate": 0, "status": "completed",
    })
    assert response.status_code == 302
    created = Booking.objects.get(start__gt=Booking.objects.earliest("start")
                                  .start)
    assert created.owner == user
    assert created.user.account == user
    assert created.hourly_rate == 250
    assert created.status == "active"


def test_cancel_post_only_and_releases_slot(authenticated_client, booking):
    path = reverse("bookings:cancel", args=[booking.pk])
    assert authenticated_client.get(path).status_code == 405
    assert authenticated_client.post(path).status_code == 302
    booking.refresh_from_db()
    assert booking.status == "cancelled"
    assert Booking.objects.filter(pk=booking.pk).exists()


def test_pagination_preserves_filter_and_owner(
    authenticated_client, booking, user
):
    Booking.objects.bulk_create([
        Booking(
            owner=user, user=booking.user, equipment=booking.equipment,
            start=booking.start + timedelta(days=i),
            end=booking.end + timedelta(days=i), hourly_rate=250,
        ) for i in range(1, 13)
    ])
    response = authenticated_client.get(reverse("bookings:list"), {
        "equipment": booking.equipment_id, "sort": "date", "page": "2",
    })
    assert response.context["page_obj"].number == 2
    assert len(response.context["bookings"]) == 3
    assert "sort=date" in response.context["query_params"]
    assert "page=" not in response.context["query_params"]
    assert all(b.owner_id == user.pk for b in response.context["bookings"])
