from django.urls import path

from bookings import views

app_name = "bookings"

urlpatterns = [
    path("", views.BookingListView.as_view(), name="list"),
    path("create/", views.BookingCreateView.as_view(), name="create"),
    path("<int:booking_id>/edit/",
         views.BookingUpdateView.as_view(), name="edit"),
    path("<int:booking_id>/cancel/", views.booking_cancel, name="cancel"),
    path("statistics/", views.statistics, name="statistics"),
    path("<int:booking_id>/",
         views.BookingDetailView.as_view(), name="detail"),
]
