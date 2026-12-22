import csv
from datetime import date

import pytest
from sqlalchemy import func, select

from ai.prediction.model import ARTIFACT, Service, load_model
from ai.prediction.train import TEST_START, generate, train, write_dataset
from app.models import Donation

PAYLOAD = dict(service_date="2026-12-25", venue="canteen", expected_guests=100,
               prepared_meals=110)
PATH = "/predictions/surplus"


def test_synthetic_export_and_split(tmp_path):
    rows = list(generate())
    assert rows == list(generate())
    assert len(rows) == 365 * 3
    assert all(0 <= y <= s.prepared_meals for s, y in rows)
    path = tmp_path / "sample.csv"
    write_dataset(path, rows)
    with path.open(encoding="utf-8") as csv_file:
        records = list(csv.DictReader(csv_file))
    assert len(records) == len(rows)
    assert path.read_text(encoding="utf-8") == (
        ARTIFACT.with_name("synthetic_meals.csv").read_text(encoding="utf-8")
    )
    assert all(row["data_source"] == "synthetic" for row in records)
    assert TEST_START == date(2025, 10, 3)
    model = train(rows)
    assert (model.train_rows, model.test_rows) == (825, 270)
    assert model.evaluation == load_model().evaluation
    assert model.coefficients == pytest.approx(load_model().coefficients, abs=1e-8)
    assert model.intercepts == pytest.approx(load_model().intercepts, abs=1e-8)
    for baseline in ("historical_fraction", "expected_guests"):
        assert model.evaluation["linear_regression"].mae_meals < model.evaluation[baseline].mae_meals


def test_test_labels_do_not_affect_fit():
    altered = [(s, y if s.service_date < TEST_START else 0) for s, y in generate()]
    model = train(altered)
    assert model.coefficients == pytest.approx(load_model().coefficients, abs=1e-8)
    assert model.intercepts == pytest.approx(load_model().intercepts, abs=1e-8)
    assert model.evaluation != load_model().evaluation


def test_prediction_access_and_no_side_effects(client, user_headers, db_session):
    assert client.post(PATH, json=PAYLOAD).status_code == 401
    for role in ("ngo", "volunteer"):
        assert client.post(PATH, json=PAYLOAD, headers=user_headers(role)).status_code == 403
    for role in ("donor", "admin"):
        headers = user_headers(role)
        result = client.post(PATH, json=PAYLOAD, headers=headers)
        assert result.status_code == 200, result.text
        data = result.json()
        assert data["data_source"] == "synthetic"
        assert data["model_version"] == "synthetic-v1"
        assert 0 <= data["surplus_meals"] <= 110
        assert data["surplus_meals"] == load_model().estimate(Service(**PAYLOAD))
        metrics = client.get("/predictions/evaluation", headers=headers)
        assert metrics.status_code == (200 if role == "admin" else 403)
        if role == "admin":
            assert metrics.json()["test_rows"] == 270
    assert db_session.scalar(select(func.count()).select_from(Donation)) == 0


@pytest.mark.parametrize("change", [
    {"expected_guests": 29}, {"expected_guests": 501}, {"prepared_meals": 99},
    {"prepared_meals": 126}, {"venue": "unknown"}, {"expected_guests": 100.5},
    {"service_date": "invalid"}, {"surplus_meals": 20},
])
def test_invalid_service(client, user_headers, change):
    result = client.post(PATH, headers=user_headers("donor"), json=PAYLOAD | change)
    assert result.status_code == 422
