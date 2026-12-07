from datetime import datetime, timedelta

import pytest
from django.contrib.auth.tokens import PasswordResetTokenGenerator
from django.urls import reverse


@pytest.mark.django_db
@pytest.mark.parametrize("name", ["register", "login", "register_done",
                                  "password_reset"])
def test_public_user_pages(client, name):
    assert client.get(reverse("users:" + name)).status_code == 200


@pytest.mark.django_db
def test_password_hash_and_authentication(account_factory, client):
    password = "Strong-Lab-Password-429!"
    account = account_factory("hash-check", password=password)
    assert account.password != password
    assert account.check_password(password)
    assert not client.login(username=account.username, password="incorrect")
    assert client.login(username=account.username, password=password)
    assert client.post(reverse("users:logout")).status_code == 302
    assert "_auth_user_id" not in client.session


def test_profile_cannot_change_username_or_privileges(
    authenticated_client, user, other_user
):
    response = authenticated_client.post(reverse("users:profile"), {
        "first_name": "Обновлено", "email": "updated@example.com",
        "username": other_user.username, "is_superuser": True,
    })
    assert response.status_code == 302
    user.refresh_from_db()
    other_user.refresh_from_db()
    assert user.first_name == "Обновлено"
    assert user.username == "student-a"
    assert not user.is_superuser
    assert other_user.email == "student-b@example.com"


def test_expired_password_reset_token(user, settings, monkeypatch):
    settings.PASSWORD_RESET_TIMEOUT = 60
    generator = PasswordResetTokenGenerator()
    issued = datetime(2026, 12, 7, 12, 0)
    monkeypatch.setattr(generator, "_now", lambda: issued)
    token = generator.make_token(user)
    assert generator.check_token(user, token)
    monkeypatch.setattr(
        generator, "_now", lambda: issued + timedelta(seconds=61)
    )
    assert not generator.check_token(user, token)
