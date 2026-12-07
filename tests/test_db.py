"""Тесты настроек подключения к PostgreSQL."""

import os

from ingestion import db


def test_db_config_defaults(monkeypatch):
    for key in (
        "POSTGRES_HOST",
        "POSTGRES_PORT",
        "POSTGRES_USER",
        "POSTGRES_PASSWORD",
        "POSTGRES_DB",
    ):
        monkeypatch.delenv(key, raising=False)

    assert db.db_config() == {
        "host": "localhost",
        "port": 5432,
        "user": "dataops",
        "password": "",
        "dbname": "shop",
    }


def test_db_config_reads_environment(monkeypatch):
    monkeypatch.setenv("POSTGRES_HOST", "db.internal")
    monkeypatch.setenv("POSTGRES_PORT", "6543")
    monkeypatch.setenv("POSTGRES_USER", "ci_user")
    monkeypatch.setenv("POSTGRES_PASSWORD", "secret")
    monkeypatch.setenv("POSTGRES_DB", "ci_db")

    assert db.db_config() == {
        "host": "db.internal",
        "port": 6543,
        "user": "ci_user",
        "password": "secret",
        "dbname": "ci_db",
    }


def test_load_env_reads_file(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "# комментарий\n"
        "\n"
        "LAB5_PLAIN=value\n"
        "LAB5_QUOTED='two words'\n"
        "LAB5_DOUBLE=\"quoted value\"\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(db, "ROOT", tmp_path)
    for key in ("LAB5_PLAIN", "LAB5_QUOTED", "LAB5_DOUBLE"):
        monkeypatch.delenv(key, raising=False)

    db.load_env()

    assert os.environ["LAB5_PLAIN"] == "value"
    assert os.environ["LAB5_QUOTED"] == "two words"
    assert os.environ["LAB5_DOUBLE"] == "quoted value"


def test_load_env_without_file_does_nothing(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "ROOT", tmp_path)
    monkeypatch.delenv("LAB5_ABSENT", raising=False)

    db.load_env()

    assert "LAB5_ABSENT" not in os.environ
