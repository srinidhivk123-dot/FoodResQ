import pytest


URL = "/ngo/requirements"
NEED = dict(food_type="vegetarian", required_quantity=20, max_capacity=30, unit=" KG ")


def test_requirement_lifecycle(client, user_headers):
    owner = user_headers()
    other = user_headers()
    response = client.post(URL, headers=owner, json=NEED)
    assert response.status_code == 201
    record = response.json()
    assert record["unit"] == "kg"
    assert record["is_active"] is True
    path = f"{URL}/{record['id']}"
    assert client.get(URL, headers=other).json() == []
    assert client.get(path, headers=other).status_code == 404
    changes = {"required_quantity": 12, "is_active": False}
    assert client.patch(path, headers=other, json=changes).status_code == 404
    assert client.get(path, headers=owner).json() == record
    result = client.patch(path, headers=owner, json=changes)
    assert result.status_code == 200
    assert result.json().items() >= changes.items()
    assert client.get(URL, headers=owner).json() == [result.json()]
    assert client.patch(path, headers=owner, json={"is_active": True}).json()["is_active"]


def test_duplicate_requirement(client, user_headers):
    headers = user_headers()
    assert client.post(URL, headers=headers, json=NEED).status_code == 201
    duplicate = NEED | {"unit": "kg"}
    assert client.post(URL, headers=headers, json=duplicate).status_code == 409
    assert client.post(URL, headers=user_headers(), json=duplicate).status_code == 201
    second = client.post(URL, headers=headers, json=NEED | {"unit": "plates"}).json()
    path = f"{URL}/{second['id']}"
    assert client.patch(path, headers=headers, json={"unit": "Kg"}).status_code == 409
    assert client.get(path, headers=headers).json() == second


@pytest.mark.parametrize("changes", [
    {"food_type": "unknown"}, {"unit": "  "}, {"required_quantity": 0},
    {"max_capacity": -1}, {"ngo_id": 2}, {"is_active": None},
])
def test_invalid_requirement(client, user_headers, changes):
    headers = user_headers()
    assert client.post(URL, headers=headers, json=NEED | changes).status_code == 422
    assert client.patch(f"{URL}/1", headers=headers, json=changes).status_code == 422


def test_empty_patch(client, user_headers):
    for path in ("/ngo/profile", f"{URL}/1"):
        assert client.patch(path, headers=user_headers(), json={}).status_code == 422
