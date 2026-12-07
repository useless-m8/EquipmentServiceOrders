from bookings.models import ServiceUser


def service_user_for(account):
    profile, _ = ServiceUser.objects.get_or_create(
        account=account,
        defaults={"name": account.name, "email": account.email,
                  "is_active": account.is_active},
    )
    return profile
