import pytest


URL = "/ngo/profile"
PROFILE = dict(latitude=10, longitude=76, max_pickup_distance_km=20,
               pickup_preparation_minutes=10)


def test_profile_lifecycle(client, user_headers):
    owner = user_headers()
    other = user_headers()
    assert client.get(URL, headers=owner).status_code == 404
    response = client.post(URL, headers=owner, json=PROFILE)
    assert response.status_code == 201
    assert response.json()["is_accepting_donations"] is False
    assert client.post(URL, headers=owner, json=PROFILE).status_code == 409
    changes = {"is_accepting_donations": True, "pickup_preparation_minutes": 0}
    assert client.patch(URL, headers=other, json=changes).status_code == 404
    assert client.get(URL, headers=other).status_code == 404
    updated = client.patch(URL, headers=owner, json=changes)
    assert updated.status_code == 200
    assert updated.json().items() >= (PROFILE | changes).items()
    assert client.get(URL, headers=owner).json() == updated.json()


@pytest.mark.parametrize("changes", [
    {"latitude": 91}, {"longitude": -181}, {"max_pickup_distance_km": 0},
    {"pickup_preparation_minutes": -1}, {"ngo_id": 1}, {"latitude": None},
])
def test_invalid_profile(client, user_headers, changes):
    headers = user_headers()
    assert client.post(URL, headers=headers, json=PROFILE | changes).status_code == 422
    assert client.patch(URL, headers=headers, json=changes).status_code == 422


@pytest.mark.parametrize("method,path", [
    ("post", URL), ("patch", URL), ("get", URL),
    ("post", "/ngo/requirements"), ("get", "/ngo/requirements"),
    ("get", "/ngo/requirements/1"), ("patch", "/ngo/requirements/1"),
])
def test_ngo_permissions(client, user_headers, method, path):
    assert client.request(method, path).status_code == 401
    assert client.request(method, path, headers=user_headers(active=False)).status_code == 401
    for headers in (user_headers(verified=False), user_headers("donor"),
                    user_headers("admin"), user_headers("volunteer")):
        assert client.request(method, path, headers=headers).status_code == 403
