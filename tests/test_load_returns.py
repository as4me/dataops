"""Тесты загрузчика возвратов: проверки до подключения к БД."""

from ingestion import load_returns


def test_missing_file_returns_error(tmp_path):
    missing = tmp_path / "returns_2099-01-01.csv"

    assert load_returns.load_returns("2099-01-01", missing) == 1


def test_missing_columns_returns_error(tmp_path):
    broken = tmp_path / "returns_2099-01-02.csv"
    broken.write_text("return_id,order_id\nRET_1,ORDER_1\n", encoding="utf-8")

    assert load_returns.load_returns("2099-01-02", broken) == 1


def test_empty_file_returns_error(tmp_path):
    empty = tmp_path / "returns_2099-01-03.csv"
    empty.write_text("", encoding="utf-8")

    assert load_returns.load_returns("2099-01-03", empty) == 1
