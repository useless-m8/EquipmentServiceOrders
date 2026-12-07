from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from bookings.admin import BookingInline
from users.models import User


class OwnedBookingInline(BookingInline):
    fk_name = "owner"


@admin.register(User)
class AccountAdmin(UserAdmin):
    list_display = ("username", "first_name", "email", "is_staff")
    inlines = (OwnedBookingInline,)
