"""Тесты observability: правило объёма, алерт, устойчивость к недоступной БД."""

from datetime import datetime, timezone

import psycopg2

from ingestion import observability


class FakeCursor:
    def __init__(self):
        self.query = None
        self.params = None

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def execute(self, query, params=None):
        self.query = query
        self.params = params


class FakeConnection:
    def __init__(self):
        self.cursor_obj = FakeCursor()
        self.closed = False

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def cursor(self):
        return self.cursor_obj

    def close(self):
        self.closed = True


def test_volume_anomaly_detected_below_threshold():
    assert observability.is_volume_anomaly(19, 100) is True
    assert observability.is_volume_anomaly(0, 1) is True


def test_volume_anomaly_not_triggered_at_or_above_threshold():
    assert observability.is_volume_anomaly(20, 100) is False
    assert observability.is_volume_anomaly(200, 200) is False


def test_volume_anomaly_without_data_is_not_anomaly():
    assert observability.is_volume_anomaly(None, 100) is False
    assert observability.is_volume_anomaly(50, None) is False
    assert observability.is_volume_anomaly(50, 0) is False


def test_write_alert_creates_file_and_prints(capsys, tmp_path):
    alert_file = tmp_path / "monitoring" / "last_alert.txt"

    observability.write_alert("P3", "аномалия объёма", path=alert_file)

    output = capsys.readouterr().out
    content = alert_file.read_text(encoding="utf-8")
    assert "[P3] ALERT: аномалия объёма" in output
    assert "[P3] ALERT: аномалия объёма" in content


def test_log_task_inserts_row_with_duration(monkeypatch):
    fake_conn = FakeConnection()
    monkeypatch.setattr(
        observability.psycopg2, "connect", lambda **kwargs: fake_conn
    )
    started = datetime(2026, 12, 16, 12, 0, 0, tzinfo=timezone.utc)
    finished = datetime(2026, 12, 16, 12, 0, 2, tzinfo=timezone.utc)

    observability.log_task(
        run_id="run_test",
        task_name="load_returns",
        started_at=started,
        finished_at=finished,
        status="success",
        row_count=1,
        batch_id="returns_2017-04-02",
        source_system="returns_csv",
    )

    assert fake_conn.closed is True
    params = fake_conn.cursor_obj.params
    assert "INSERT INTO meta.ingestion_log" in fake_conn.cursor_obj.query
    assert params == (
        "run_test",
        "ecommerce_daily",
        "load_returns",
        started,
        finished,
        2.0,
        "success",
        1,
        "returns_2017-04-02",
        "returns_csv",
        None,
    )


def test_log_task_does_not_crash_when_db_unavailable(monkeypatch, capsys):
    def broken_connect(**kwargs):
        raise psycopg2.OperationalError("db down")

    monkeypatch.setattr(observability.psycopg2, "connect", broken_connect)
    now = datetime(2026, 12, 16, 12, 0, tzinfo=timezone.utc)

    observability.log_task(
        run_id="run_test",
        task_name="load_returns",
        started_at=now,
        finished_at=now,
        status="success",
    )

    assert "WARN" in capsys.readouterr().err


def test_get_baseline_returns_none_when_db_unavailable(monkeypatch):
    def broken_connect(**kwargs):
        raise psycopg2.OperationalError("db down")

    monkeypatch.setattr(observability.psycopg2, "connect", broken_connect)

    assert observability.get_baseline("load_returns") is None
