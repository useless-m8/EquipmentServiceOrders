from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import transaction
from django.urls import reverse_lazy
from django.views.generic import CreateView, TemplateView, UpdateView

from core.web import DataMixin
from users.forms import ProfileForm, RegistrationForm
from users.services import service_user_for


class RegisterView(DataMixin, CreateView):
    form_class = RegistrationForm
    template_name = "registration/form.html"
    title_page = "Регистрация"
    success_url = reverse_lazy("users:register_done")

    def form_valid(self, form):
        with transaction.atomic():
            response = super().form_valid(form)
            service_user_for(self.object)
            return response


class RegisterDoneView(DataMixin, TemplateView):
    template_name = "registration/done.html"
    title_page = "Регистрация завершена"
    extra_context = {"notice": "Учётная запись создана. Теперь можно войти."}


class ProfileView(LoginRequiredMixin, DataMixin, UpdateView):
    form_class = ProfileForm
    template_name = "registration/form.html"
    title_page = "Мой профиль"
    success_url = reverse_lazy("users:profile")

    def get_object(self, queryset=None):
        return self.request.user

    def form_valid(self, form):
        with transaction.atomic():
            response = super().form_valid(form)
            profile = service_user_for(self.object)
            profile.name = self.object.name
            profile.email = self.object.email
            profile.save(update_fields=["name", "email"])
            return response
