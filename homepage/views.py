from django.views.generic import TemplateView
from core.web import DataMixin
from django.http import HttpRequest, HttpResponse
from django.shortcuts import render


class HomeView(DataMixin, TemplateView):
    template_name = "homepage/index.html"
    title_page = "Бронирование оборудования"


def page_not_found(
    request: HttpRequest, exception: Exception,
) -> HttpResponse:
    return render(request, "404.html", {
        "title": "Страница не найдена",
    }, status=404)
