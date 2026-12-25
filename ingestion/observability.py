"""Наблюдаемость пайплайна: журнал запусков, проверка объёма и алерты.

Используется оркестратором dag_orchestrator.py:
- log_task — пишет строку в meta.ingestion_log;
- get_baseline — берёт обычный row_count из прошлых успешных запусков;
- is_volume_anomaly — правило объёма (< 20% от baseline);
- write_alert — печатает ALERT и пишет monitoring/last_alert.txt.
"""

import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path

import psycopg2

try:
    from .db import ROOT, db_config
except ImportError:
    from db import ROOT, db_config

PIPELINE_NAME = "ecommerce_daily"
VOLUME_THRESHOLD = 0.2
ALERT_FILE = ROOT / "monitoring" / "last_alert.txt"


def log_task(
    *,
    run_id: str,
    task_name: str,
    started_at: datetime,
    finished_at: datetime,
    status: str,
    row_count: int | None = None,
    batch_id: str | None = None,
    source_system: str | None = None,
    error_message: str | None = None,
) -> None:
    """Записать результат шага в meta.ingestion_log. Ошибка записи не роняет pipeline."""
    duration = round((finished_at - started_at).total_seconds(), 2)
    try:
        conn = psycopg2.connect(**db_config())
    except psycopg2.Error as exc:
        print(f"WARN: не удалось подключиться к meta.ingestion_log: {exc}", file=sys.stderr)
        return
    try:
        with conn, conn.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO meta.ingestion_log
                    (run_id, pipeline_name, task_name, started_at, finished_at,
                     duration_seconds, status, row_count, batch_id, source_system, error_message)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    run_id,
                    PIPELINE_NAME,
                    task_name,
                    started_at,
                    finished_at,
                    duration,
                    status,
                    row_count,
                    batch_id,
                    source_system,
                    error_message,
                ),
            )
    except psycopg2.Error as exc:
        print(f"WARN: не удалось записать в meta.ingestion_log: {exc}", file=sys.stderr)
    finally:
        conn.close()


def get_baseline(task_name: str, limit: int = 5) -> int | None:
    """Обычный row_count: медиана последних успешных запусков задачи."""
    query = """
        SELECT row_count
        FROM (
            SELECT row_count
            FROM meta.ingestion_log
            WHERE pipeline_name = %s
              AND task_name = %s
              AND status = 'success'
              AND row_count IS NOT NULL
            ORDER BY finished_at DESC
            LIMIT %s
        ) AS recent
    """
    try:
        conn = psycopg2.connect(**db_config())
    except psycopg2.Error:
        return None
    try:
        with conn, conn.cursor() as cursor:
            cursor.execute(query, (PIPELINE_NAME, task_name, limit))
            values = [row[0] for row in cursor.fetchall()]
    except psycopg2.Error:
        return None
    finally:
        conn.close()
    if not values:
        return None
    return int(statistics.median(values))


def is_volume_anomaly(
    row_count: int | None,
    baseline: int | None,
    threshold: float = VOLUME_THRESHOLD,
) -> bool:
    """True, если строк меньше 20% от обычного объёма."""
    if row_count is None or baseline is None or baseline <= 0:
        return False
    return row_count < baseline * threshold


def write_alert(severity: str, message: str, path: Path = ALERT_FILE) -> None:
    """Напечатать ALERT и сохранить последний алерт в monitoring/last_alert.txt."""
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    line = f"{now} [{severity}] ALERT: {message}"
    print(line)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(line + "\n", encoding="utf-8")