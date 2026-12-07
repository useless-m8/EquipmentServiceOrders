from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import resolve
from django.views.generic import TemplateView

from bookings.views import BookingCreateView, BookingListView
from homepage.views import HomeView


class CBVTests(TestCase):
    def setUp(self):
        self.client.force_login(
            get_user_model().objects.create_user(username="cbv")
        )

    def test_routes_use_class_views(self):
        self.assertIs(resolve("/bookings/").func.view_class, BookingListView)
        self.assertIs(
            resolve("/bookings/create/").func.view_class, BookingCreateView
        )
        self.assertTrue(issubclass(HomeView, TemplateView))

    def test_empty_list_context_and_page_fallback(self):
        response = self.client.get("/bookings/?page=999&q=test")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["page_obj"].number, 1)
        self.assertEqual(response.context["active_count"], 0)
        self.assertEqual(response.context["title"], "Бронирования")
        self.assertEqual(response.context["query_params"], "q=test")
