from datetime import timedelta

import pytest
from django.utils import timezone

from bookings.models import Booking
from equipment.models import Equipment
from users.services import service_user_for


@pytest.fixture
def account_factory(db, django_user_model):
    def create(username, **kwargs):
        return django_user_model.objects.create_user(
            username=username, email=f"{username}@example.com", **kwargs
        )
    return create


@pytest.fixture
def user(account_factory):
    return account_factory("student-a", first_name="Студент А")


@pytest.fixture
def other_user(account_factory):
    return account_factory("student-b", first_name="Студент Б")


@pytest.fixture
def equipment(db):
    return Equipment.objects.create(name="Проектор", hourly_rate=250)


@pytest.fixture
def booking(user, equipment):
    start = (timezone.now() + timedelta(days=10)).replace(
        second=0, microsecond=0
    )
    return Booking.objects.create(
        owner=user, user=service_user_for(user), equipment=equipment,
        start=start, end=start + timedelta(hours=2), hourly_rate=250,
    )


@pytest.fixture
def authenticated_client(client, user):
    client.force_login(user)
    return client


@pytest.fixture
def booking_data(booking):
    return {
        "equipment": booking.equipment_id,
        "start": timezone.localtime(
            booking.start + timedelta(days=1)
        ).strftime("%Y-%m-%dT%H:%M"),
        "end": timezone.localtime(
            booking.end + timedelta(days=1)
        ).strftime("%Y-%m-%dT%H:%M"),
    }
