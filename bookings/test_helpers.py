from django.contrib.auth import get_user_model

from bookings.models import Booking


def login_service_user(client, profile):
    account = get_user_model().objects.create_user(
        username=f"test-{profile.pk}", email=profile.email,
        first_name=profile.name,
    )
    profile.account = account
    profile.save(update_fields=["account"])
    Booking.objects.filter(user=profile).update(owner=account)
    client.force_login(account)
    return account
