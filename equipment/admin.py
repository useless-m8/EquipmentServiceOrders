from django.contrib import admin

from bookings.admin import BookingInline
from equipment.models import Equipment


@admin.register(Equipment)
class EquipmentAdmin(admin.ModelAdmin):
    list_display = ("name", "hourly_rate", "is_working", "is_premium")
    list_filter = ("is_working", "is_premium")
    search_fields = ("name", "slug")
    ordering = ("name", "pk")
    readonly_fields = ("slug", "is_premium")
    inlines = (BookingInline,)
