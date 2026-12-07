from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.db.models.deletion import ProtectedError

from bookings.models import Booking
from equipment.queries import available_equipment


@pytest.mark.parametrize("minutes,cost", [
    (1, "250"), (60, "250"), (61, "500"), (150, "750"),
])
def test_cost_rounds_up_and_uses_saved_rate(booking, minutes, cost):
    booking.end = booking.start + timedelta(minutes=minutes)
    booking.equipment.hourly_rate = 999
    booking.equipment.save()
    assert booking.cost == Decimal(cost)


@pytest.mark.parametrize("status", ["active", "cancelled", "completed"])
def test_status_queryset_membership(booking, status):
    booking.status = status
    booking.save()
    for name in ["active", "cancelled", "completed"]:
        assert getattr(Booking.objects, name)().exists() == (status == name)
    assert booking.user.bookings.get() == booking
    assert booking.owner.owned_bookings.get() == booking
    assert str(booking) == f"Бронь №{booking.pk}: {booking.equipment}"


@pytest.mark.parametrize("offset,occupied", [
    (-2, False), (-1, False), (-0.5, True), (0, True), (2, False),
])
def test_overlap_boundaries(booking, offset, occupied):
    start = booking.start + timedelta(hours=offset)
    end = start + timedelta(hours=1)
    assert Booking.objects.overlapping(start, end).exists() == occupied
    assert available_equipment(start, end).exists() != occupied


@pytest.mark.parametrize("status", ["cancelled", "completed"])
def test_closed_booking_frees_equipment(booking, status):
    booking.status = status
    booking.save()
    assert available_equipment(booking.start, booking.end).exists()
    assert not Booking.objects.overlapping(booking.start, booking.end).exists()


def test_model_validation_and_protected_relations(booking):
    booking.full_clean()
    with pytest.raises(ProtectedError):
        booking.owner.delete()
    booking.end = booking.start
    with pytest.raises(ValidationError):
        booking.full_clean()
