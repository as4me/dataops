"""Учебный оркестратор pipeline ecommerce_daily.

Это облегчённая замена Airflow для лабораторных №3 и №7:
- явные зависимости между шагами (шаги выполняются последовательно);
- retries (по умолчанию 2 повтора на задачу);
- timeout на каждую попытку;
- остановка pipeline при ошибке;
- логирование каждого шага;
- журнал запусков в meta.ingestion_log (лаба 7);
- проверка аномалии объёма: row_count < 20% от baseline → алерт и остановка;
- алерты в консоль и monitoring/last_alert.txt.

Граф:
load_ops_snapshot -> load_api_inventory -> load_returns
    -> raw_quality_check -> dbt_run -> dbt_test
"""

import argparse
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import psycopg2

from ingestion.db import db_config, load_env
from ingestion.observability import (
    get_baseline,
    is_volume_anomaly,
    log_task,
    write_alert,
)

ROOT = Path(__file__).resolve().parent


def run_task(
    task_name: str,
    command: list[str],
    retries: int,
    timeout: int,
) -> tuple[bool, str | None]:
    attempts = retries + 1
    last_error: str | None = None

    for attempt in range(1, attempts + 1):
        print(f"\n[{task_name}] попытка {attempt}/{attempts}: {' '.join(command)}")
        try:
            result = subprocess.run(command, cwd=ROOT, timeout=timeout)
        except subprocess.TimeoutExpired:
            last_error = f"timeout {timeout} секунд"
            print(f"FAIL [{task_name}] {last_error}.")
            continue
        except FileNotFoundError as exc:
            last_error = f"команда не найдена: {exc}"
            print(f"FAIL [{task_name}] {last_error}")
            return False, last_error

        if result.returncode == 0:
            print(f"OK   [{task_name}] успешно выполнено.")
            return True, None

        last_error = f"код возврата {result.returncode}"
        print(f"FAIL [{task_name}] {last_error}.")
        if attempt < attempts:
            print("     Повтор через 2 секунды...")
            time.sleep(2)

    print(f"КРИТИЧЕСКАЯ ОШИБКА: задача {task_name} не выполнена после {attempts} попыток.")
    return False, last_error


def fetch_row_count(query: str, params: tuple = ()) -> int | None:
    """Получить row_count из БД после успешной загрузки."""
    try:
        conn = psycopg2.connect(**db_config())
    except psycopg2.Error as exc:
        print(f"WARN: не удалось получить row_count: {exc}", file=sys.stderr)
        return None

    try:
        with conn, conn.cursor() as cursor:
            cursor.execute(query, params)
            return int(cursor.fetchone()[0])
    except psycopg2.Error as exc:
        print(f"WARN: не удалось получить row_count: {exc}", file=sys.stderr)
        return None
    finally:
        conn.close()


def run_pipeline(args: argparse.Namespace) -> int:
    load_env()

    python = sys.executable
    dbt = shutil.which("dbt")
    if not dbt:
        print("ОШИБКА: dbt не найден в PATH. Установите dbt-postgres.", file=sys.stderr)
        return 1

    run_id = datetime.now(timezone.utc).strftime("run_%Y%m%dT%H%M%SZ")
    ops_batch = f"ops_{args.date}"
    inventory_batch = f"inventory_{args.date}"
    returns_batch = f"returns_{args.date}"

    tasks = [
        {
            "name": "load_ops_snapshot",
            "command": [python, "ingestion/load_ops_snapshot.py", "--batch-id", ops_batch],
            "batch_id": ops_batch,
            "source_system": "ops_postgres",
            "row_count_sql": "SELECT COUNT(*) FROM raw.raw_orders WHERE batch_id = %s",
            "row_count_params": (ops_batch,),
        },
        {
            "name": "load_api_inventory",
            "command": [python, "ingestion/load_inventory.py", "--batch-id", inventory_batch],
            "batch_id": inventory_batch,
            "source_system": "dummyjson",
            "row_count_sql": "SELECT COUNT(*) FROM raw.raw_inventory WHERE batch_id = %s",
            "row_count_params": (inventory_batch,),
        },
        {
            "name": "load_returns",
            "command": [python, "ingestion/load_returns.py", "--date", args.date],
            "batch_id": returns_batch,
            "source_system": "returns_csv",
            "row_count_sql": "SELECT COUNT(*) FROM raw.raw_returns WHERE batch_id = %s",
            "row_count_params": (returns_batch,),
        },
        {
            "name": "raw_quality_check",
            "command": [python, "scripts/raw_quality_check.py"],
        },
        {
            "name": "dbt_run",
            "command": [dbt, "run", "--project-dir", "dbt", "--profiles-dir", "dbt"],
        },
        {
            "name": "dbt_test",
            "command": [dbt, "test", "--project-dir", "dbt", "--profiles-dir", "dbt"],
        },
    ]

    print(f"ЗАПУСК ПАЙПЛАЙНА (ecommerce_daily), run_id={run_id}")

    for task in tasks:
        task_name = task["name"]
        started_at = datetime.now(timezone.utc)
        ok, error_message = run_task(task_name, task["command"], args.retries, args.timeout)
        finished_at = datetime.now(timezone.utc)

        row_count = None
        if ok and "row_count_sql" in task:
            row_count = fetch_row_count(task["row_count_sql"], task["row_count_params"])

        if not ok:
            log_task(
                run_id=run_id,
                task_name=task_name,
                started_at=started_at,
                finished_at=finished_at,
                status="failed",
                row_count=row_count,
                batch_id=task.get("batch_id"),
                source_system=task.get("source_system"),
                error_message=error_message,
            )
            write_alert("P1", f"задача {task_name} не выполнена: {error_message}")
            return 1

        if row_count is not None:
            baseline = get_baseline(task_name)
            if is_volume_anomaly(row_count, baseline):
                message = (
                    f"аномалия объёма {task_name}: {row_count} строк "
                    f"при обычном {baseline} (порог 20%)"
                )
                log_task(
                    run_id=run_id,
                    task_name=task_name,
                    started_at=started_at,
                    finished_at=finished_at,
                    status="failed",
                    row_count=row_count,
                    batch_id=task.get("batch_id"),
                    source_system=task.get("source_system"),
                    error_message=message,
                )
                print(f"КРИТИЧЕСКАЯ ОШИБКА: {message}")
                write_alert("P3", message)
                return 1

        log_task(
            run_id=run_id,
            task_name=task_name,
            started_at=started_at,
            finished_at=finished_at,
            status="success",
            row_count=row_count,
            batch_id=task.get("batch_id"),
            source_system=task.get("source_system"),
        )

    print("\nПАЙПЛАЙН УСПЕШНО ЗАВЕРШЕН!")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Оркестратор учебного Data Pipeline")
    parser.add_argument("--date", default="2017-04-02", help="Дата CSV с возвратами (YYYY-MM-DD)")
    parser.add_argument("--retries", type=int, default=2, help="Количество повторов на задачу")
    parser.add_argument("--timeout", type=int, default=180, help="Timeout одной попытки, секунды")
    args = parser.parse_args()
    return run_pipeline(args)


if __name__ == "__main__":
    sys.exit(main())