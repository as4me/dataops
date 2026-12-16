-- SQL-запросы для дашборда мониторинга (Grafana / Metabase / Superset).
-- Источник: meta.ingestion_log (sql/init_meta.sql).
-- Все временные метки хранятся в UTC (TIMESTAMPTZ).

-- 1. SLI success rate / SLO >= 99%: доля успешных запусков ecommerce_daily за 30 дней.
-- Запуск успешен, если все его задачи завершились со статусом success.
WITH runs AS (
    SELECT
        run_id,
        MIN(started_at) AS started_at,
        BOOL_AND(status = 'success') AS run_success
    FROM meta.ingestion_log
    WHERE pipeline_name = 'ecommerce_daily'
      AND started_at >= NOW() - INTERVAL '30 days'
    GROUP BY run_id
)
SELECT
    COUNT(*) AS runs_total,
    COUNT(*) FILTER (WHERE run_success) AS runs_success,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE run_success) / NULLIF(COUNT(*), 0),
        2
    ) AS success_rate_pct
FROM runs;


-- 2. SLI freshness_hours: сколько часов прошло с последнего успешного завершения.
-- Пока CORE/MART не реализованы, это прокси по последнему успешному dbt_test.
SELECT
    MAX(finished_at) AS last_success_at,
    ROUND(
        EXTRACT(EPOCH FROM (NOW() - MAX(finished_at))) / 3600.0,
        2
    ) AS freshness_hours
FROM meta.ingestion_log
WHERE pipeline_name = 'ecommerce_daily'
  AND task_name = 'dbt_test'
  AND status = 'success';


-- 3. Последние провалы: что, когда и почему сломалось (таблица для разбора инцидента).
SELECT
    run_id,
    task_name,
    status,
    row_count,
    duration_seconds,
    error_message,
    finished_at
FROM meta.ingestion_log
WHERE pipeline_name = 'ecommerce_daily'
  AND status = 'failed'
ORDER BY finished_at DESC
LIMIT 20;


-- 4. Объём загрузок по запускам (time series для контроля volume anomaly).
-- baseline здесь — среднее по предыдущим строкам задачи, чтобы видеть тренд;
-- оркестратор сравнивает с медианой последних 5 успешных запусков.
WITH load_runs AS (
    SELECT
        run_id,
        task_name,
        finished_at,
        row_count,
        AVG(row_count) OVER (
            PARTITION BY task_name
            ORDER BY finished_at
            ROWS BETWEEN 5 PRECEDING AND 1 PRECEDING
        ) AS baseline_avg
    FROM meta.ingestion_log
    WHERE pipeline_name = 'ecommerce_daily'
      AND task_name IN ('load_ops_snapshot', 'load_api_inventory', 'load_returns')
      AND status = 'success'
      AND row_count IS NOT NULL
)
SELECT
    run_id,
    task_name,
    finished_at,
    row_count,
    ROUND(baseline_avg, 2) AS baseline,
    ROUND(row_count / NULLIF(baseline_avg, 0), 3) AS volume_ratio
FROM load_runs
ORDER BY finished_at DESC
LIMIT 50;


-- 5. Дополнительно: test pass rate по успешным запускам dbt_test.
-- Точный per-test pass rate берётся из dbt/target/run_results.json.
WITH dbt_runs AS (
    SELECT
        run_id,
        status
    FROM meta.ingestion_log
    WHERE pipeline_name = 'ecommerce_daily'
      AND task_name = 'dbt_test'
      AND started_at >= NOW() - INTERVAL '30 days'
)
SELECT
    COUNT(*) AS dbt_test_runs,
    COUNT(*) FILTER (WHERE status = 'success') AS dbt_test_success,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE status = 'success') / NULLIF(COUNT(*), 0),
        2
    ) AS test_pass_rate_pct
FROM dbt_runs;
