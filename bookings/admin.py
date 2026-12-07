from django.contrib import admin

from bookings.models import Booking, ServiceUser


class BookingInline(admin.TabularInline):
    model = Booking
    extra = 0
    fields = ("user", "equipment", "start", "end", "status", "hourly_rate")
    readonly_fields = fields
    show_change_link = True
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False

    def get_queryset(self, request):
        return (
            super().get_queryset(request).select_related("user", "equipment")
        )


@admin.register(ServiceUser)
class ServiceUserAdmin(admin.ModelAdmin):
    list_display = ("name", "email", "is_active")
    search_fields = ("name", "email")
    list_filter = ("is_active",)
    ordering = ("name", "pk")
    inlines = (BookingInline,)


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = (
        "id", "owner", "user", "equipment", "start", "end", "status"
    )
    list_filter = ("status", "equipment", "start")
    search_fields = ("user__name", "user__email", "equipment__name")
    ordering = ("-start", "pk")
    list_select_related = ("user", "equipment")
    autocomplete_fields = ("owner", "user", "equipment")
    date_hierarchy = "start"


admin.site.site_header = "Технопрокат — администрирование"
admin.site.site_title = "Технопрокат"
admin.site.index_title = "Управление оборудованием и бронированиями"
