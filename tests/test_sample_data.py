"""Проверки sample-данных, на которых работает CI."""

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def test_customers_sample_is_valid():
    rows = read_csv(ROOT / "data" / "samples" / "customers_sample.csv")

    assert len(rows) == 200
    assert len({row["customer_id"] for row in rows}) == len(rows)
    assert all(row["customer_id"] for row in rows)


def test_orders_sample_is_valid():
    rows = read_csv(ROOT / "data" / "samples" / "orders_sample.csv")

    assert len(rows) == 200
    assert len({row["order_id"] for row in rows}) == len(rows)
    assert all(row["customer_id"] for row in rows)


def test_orders_reference_existing_customers():
    customers = read_csv(ROOT / "data" / "samples" / "customers_sample.csv")
    orders = read_csv(ROOT / "data" / "samples" / "orders_sample.csv")
    customer_ids = {row["customer_id"] for row in customers}

    assert {row["customer_id"] for row in orders} <= customer_ids


def test_ci_returns_fixture_is_valid():
    rows = read_csv(ROOT / "data" / "returns" / "incoming" / "returns_2017-04-02.csv")

    assert rows
    assert all(row["order_id"] for row in rows)
    assert all(float(row["refund_amount"]) >= 0 for row in rows)


def test_ci_inventory_fixture_is_valid():
    rows = read_csv(ROOT / "data" / "samples" / "inventory_sample.csv")

    assert len(rows) == 3
    assert len({row["product_id"] for row in rows}) == len(rows)
    assert all(row["batch_id"] == "inventory_ci" for row in rows)
