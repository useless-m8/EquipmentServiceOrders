from django.urls import path

from equipment import views

app_name = "equipment"

urlpatterns = [
    path("", views.equipment_list, name="list"),
    path("<int:equipment_id>/", views.equipment_detail,
         name="detail"),
]
