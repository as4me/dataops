"""Тесты загрузчика товаров DummyJSON без реального API."""

from ingestion import load_inventory


class FakeResponse:
    def __init__(self, payload: bytes):
        self._payload = payload

    def read(self) -> bytes:
        return self._payload

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


def test_fetch_products_parses_json(monkeypatch):
    monkeypatch.setattr(
        load_inventory.urllib.request,
        "urlopen",
        lambda request, timeout: FakeResponse(b'{"products": [{"id": 1}]}'),
    )

    assert load_inventory.fetch_products("https://example.test/products") == [{"id": 1}]


def test_fetch_products_handles_empty_payload(monkeypatch):
    monkeypatch.setattr(
        load_inventory.urllib.request,
        "urlopen",
        lambda request, timeout: FakeResponse(b"{}"),
    )

    assert load_inventory.fetch_products("https://example.test/products") == []


def test_empty_api_response_fails_before_db(monkeypatch):
    monkeypatch.setattr(load_inventory, "fetch_products", lambda url: [])

    assert load_inventory.load_inventory("https://example.test/products", "ci_batch") == 1
