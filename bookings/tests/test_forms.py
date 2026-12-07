from datetime import timedelta

import pytest
from django.utils import timezone

from bookings.forms import BookingForm


@pytest.mark.parametrize("field,value", [
    ("start", "2020-01-01T10:00"), ("start", "bad"),
    ("end", "2020-01-01T10:00"), ("equipment", "99999"),
])
def test_invalid_form_rejected(booking_data, user, field, value):
    form = BookingForm({**booking_data, field: value}, account=user)
    assert not form.is_valid()
    assert form.errors


def test_conflict_self_exclusion_and_cancelled_slot(booking, user):
    data = {
        "equipment": booking.equipment_id,
        "start": timezone.localtime(booking.start).strftime("%Y-%m-%dT%H:%M"),
        "end": timezone.localtime(booking.end).strftime("%Y-%m-%dT%H:%M"),
    }
    duplicate = BookingForm(data, account=user)
    assert not duplicate.is_valid()
    assert duplicate.non_field_errors()
    edit = BookingForm(data, instance=booking, account=user)
    assert edit.is_valid(), edit.errors
    booking.cancel()
    duplicate = BookingForm(data, account=user)
    assert duplicate.is_valid(), duplicate.errors
    later = {**data, "start": timezone.localtime(
        booking.end).strftime("%Y-%m-%dT%H:%M"),
        "end": timezone.localtime(booking.end + timedelta(hours=1))
        .strftime("%Y-%m-%dT%H:%M")}
    assert BookingForm(later, account=user).is_valid()
