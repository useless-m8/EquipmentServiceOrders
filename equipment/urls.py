from django.urls import path

from equipment import views

app_name = "equipment"

urlpatterns = [
    path("", views.equipment_list, name="list"),
    path("available/", views.equipment_available, name="available"),
    path("<int:equipment_id>/image/", views.equipment_image, name="image"),
    path("item/<slug:slug>/", views.equipment_detail, name="slug_detail"),
    path("<int:equipment_id>/", views.equipment_detail, name="detail"),
]
