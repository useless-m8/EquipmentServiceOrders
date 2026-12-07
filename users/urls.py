from django.contrib.auth import views as auth
from django.urls import path, reverse_lazy

from users import views
from users.forms import LoginForm

app_name = "users"
urlpatterns = [
    path("register/", views.RegisterView.as_view(), name="register"),
    path("register/done/", views.RegisterDoneView.as_view(),
         name="register_done"),
    path("login/", auth.LoginView.as_view(
        template_name="registration/login.html", authentication_form=LoginForm,
        extra_context={"title": "Вход"}), name="login"),
    path("logout/", auth.LogoutView.as_view(), name="logout"),
    path("profile/", views.ProfileView.as_view(), name="profile"),
    path("password/change/", auth.PasswordChangeView.as_view(
        template_name="registration/form.html",
        success_url=reverse_lazy("users:password_change_done"),
        extra_context={"title": "Сменить пароль"}), name="password_change"),
    path("password/change/done/", auth.PasswordChangeDoneView.as_view(
        template_name="registration/done.html",
        extra_context={"title": "Пароль изменён"}),
        name="password_change_done"),
    path("password/reset/", auth.PasswordResetView.as_view(
        template_name="registration/form.html",
        email_template_name="registration/password_reset_email.txt",
        subject_template_name="registration/password_reset_subject.txt",
        success_url=reverse_lazy("users:password_reset_done"),
        extra_context={"title": "Восстановление пароля"}),
        name="password_reset"),
    path("password/reset/done/", auth.PasswordResetDoneView.as_view(
        template_name="registration/done.html",
        extra_context={"title": "Проверьте почту", "notice":
                       "Если адрес зарегистрирован, письмо сохранено."}),
         name="password_reset_done"),
    path("reset/<uidb64>/<token>/", auth.PasswordResetConfirmView.as_view(
        template_name="registration/form.html",
        success_url=reverse_lazy("users:password_reset_complete"),
        extra_context={"title": "Новый пароль"}),
        name="password_reset_confirm"),
    path("reset/complete/", auth.PasswordResetCompleteView.as_view(
        template_name="registration/done.html",
        extra_context={"title": "Пароль восстановлен"}),
        name="password_reset_complete"),
]
