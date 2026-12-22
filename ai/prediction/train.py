"""Reproduce the synthetic dataset, chronological evaluation and JSON model."""

import argparse
import csv
from datetime import date, timedelta
from pathlib import Path
from random import Random

from math import sqrt
from statistics import fmean, linear_regression

from ai.prediction.model import ARTIFACT, VENUES, Metrics, Model, Service, segment

SEED = 2026
START = date(2025, 1, 1)
TEST_START = START + timedelta(days=275)


def generate():
    rng = Random(SEED)
    for offset in range(365):
        day = START + timedelta(days=offset)
        for venue in VENUES:
            expected = rng.randint(30, 500)
            prepared = rng.randint(expected, expected * 5 // 4)
            service = Service(service_date=day, venue=venue, expected_guests=expected,
                              prepared_meals=prepared)
            # Simulated attendance varies by venue, weekend and random service noise.
            rate = {"canteen": 0.93, "restaurant": 0.89, "event": 0.82}[venue]
            if day.weekday() >= 5:
                rate -= 0.04
            demand = max(0, round(expected * rng.gauss(rate, 0.065)))
            yield service, max(0, prepared - demand)


def train(rows):
    training = [(s, y) for s, y in rows if s.service_date < TEST_START]
    testing = [(s, y) for s, y in rows if s.service_date >= TEST_START]
    groups = {}
    for service, surplus in training:
        groups.setdefault(segment(service), []).append(
            (service.expected_guests, service.prepared_meals - surplus)
        )
    fits = {}
    for key, samples in sorted(groups.items()):
        guests, consumed = zip(*samples)
        fits[key] = linear_regression(guests, consumed)
    model = Model(version="synthetic-v1", data_source="synthetic", seed=SEED,
                  train_rows=len(training), test_rows=len(testing), test_start=TEST_START,
                  intercepts={k: round(fit.intercept, 10) for k, fit in fits.items()},
                  coefficients={k: round(fit.slope, 10) for k, fit in fits.items()},
                  evaluation={})
    fraction = sum(y for _, y in training) / sum(s.prepared_meals for s, _ in training)
    actual = [y for _, y in testing]
    predictions = {
        "expected_guests": [s.prepared_meals - s.expected_guests for s, _ in testing],
        "historical_fraction": [round(fraction * s.prepared_meals) for s, _ in testing],
        "linear_regression": [model.estimate(s) for s, _ in testing],
    }
    for name, values in predictions.items():
        errors = [a - p for a, p in zip(actual, values, strict=True)]
        model.evaluation[name] = Metrics(
            mae_meals=round(fmean(abs(e) for e in errors), 3),
            rmse_meals=round(sqrt(fmean(e * e for e in errors)), 3),
        )
    return model


def write_dataset(path, rows):
    with path.open("w", newline="", encoding="utf-8") as output:
        writer = csv.writer(output, lineterminator="\n")
        writer.writerow(["data_source", "service_date", "venue", "expected_guests",
                         "prepared_meals", "surplus_meals"])
        for service, surplus in rows:
            writer.writerow(["synthetic", service.service_date, service.venue,
                             service.expected_guests, service.prepared_meals, surplus])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, help="Optional synthetic data export")
    args = parser.parse_args()
    rows = list(generate())
    if args.csv:
        write_dataset(args.csv, rows)
    artifact = train(rows).model_dump_json(indent=2)
    ARTIFACT.write_text(artifact + "\n", encoding="utf-8")
    print(artifact)
