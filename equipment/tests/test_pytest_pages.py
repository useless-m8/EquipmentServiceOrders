import pytest
from django.urls import resolve, reverse


@pytest.mark.django_db
@pytest.mark.parametrize("name", ["homepage:index", "equipment:list",
                                  "equipment:available",
                                  "bookings:statistics"])
def test_public_routes(client, name):
    path = reverse(name)
    assert resolve(path).url_name == name.split(":")[1]
    assert client.get(path).status_code == 200


def test_missing_equipment(client, equipment):
    response = client.get(reverse("equipment:detail", args=[999999]))
    assert response.status_code == 404
