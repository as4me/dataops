# SLA, SLO, SLI и алерты (лаба 7)

Документ закрывает задания B и D практики 7 и связывает их с мониторингом
pipeline `ecommerce_daily` (задания A и C).

## 1. Что уже есть в проекте (задания A и C)

- `sql/init_meta.sql` создаёт схему `meta` и таблицу `meta.ingestion_log` -
  журнал каждого шага pipeline;
- `ingestion/observability.py`:
  - `log_task` - вставляет строку о задаче в журнал;
  - `get_baseline` - медиана `row_count` последних 5 успешных запусков задачи;
  - `is_volume_anomaly` - правило `row_count < 0.2 * baseline`;
  - `write_alert` - печатает `ALERT: ...` и пишет `monitoring/last_alert.txt`;
- `dag_orchestrator.py` пишет по строке на каждую из 6 задач с общим `run_id`
  (`run_YYYYMMDDTHHMMSSZ`), а при аномалии объёма останавливает pipeline
  с кодом возврата 1 и пишет P3-алерт.

### Журнал `meta.ingestion_log`

| Колонка | Смысл |
|---|---|
| `log_id` | суррогатный ключ записи |
| `run_id` | идентификатор запуска, общий для всех задач запуска |
| `pipeline_name` | имя DAG (`ecommerce_daily`) |
| `task_name` | задача |
| `started_at` / `finished_at` | время начала и окончания (UTC) |
| `duration_seconds` | длительность задачи, секунды |
| `status` | `success` или `failed` |
| `row_count` | сколько строк загружено; `NULL` у проверок и dbt |
| `batch_id` | батч загрузки (`ops_...`, `inventory_...`, `returns_...`) |
| `source_system` | источник (`ops_postgres`, `dummyjson`, `returns_csv`) |
| `error_message` | причина провала или аномалии объёма |

Для `load_ops_snapshot` в `row_count` пишется число заказов (`raw_orders`),
для `load_api_inventory` - число товаров, для `load_returns` - число возвратов.
У `raw_quality_check`, `dbt_run`, `dbt_test` объём не считается (`NULL`).

### Volume anomaly (задание C)

Baseline - медиана `row_count` последних 5 успешных запусков той же задачи.
Если новый `row_count < 0.2 * baseline` (меньше 20% обычного объёма), запуск
считается аномальным:

1. задача пишется в журнал со статусом `failed` и текстом аномалии;
2. печатается `ALERT: ...` с severity `P3`;
3. алерт сохраняется в `monitoring/last_alert.txt`;
4. следующие шаги не запускаются, pipeline возвращает код 1.

Первый запуск baseline только создаёт: сравнивать пока не с чем.
Демо на урезанном файле возвратов: было 1 строка, стал файл только с
заголовком (0 строк) → `0 < 0.2 * 1` → сработал P3-алерт.

## 2. SLA, SLO и SLI (задание B)

- **SLA** - обещание потребителю: какой результат и к какому сроку он получит.
- **SLO** - внутренняя цель по надёжности, выраженная числом.
- **SLI** - то, что мы реально измеряем, чтобы понять, выполняем ли SLO.

| Тип | Формулировка | Как измеряем |
|---|---|---|
| **SLA** | Данные за предыдущий день в `mart_sales_daily` готовы к **08:00 Europe/Moscow** | Готовность витрины с данными за вчера к 08:00 МСК |
| **SLO** | **≥ 99%** успешных запусков `ecommerce_daily` в течение месяца | Доля запусков, где все задачи завершились `success`; цель 99% |
| **SLI** | Share of successful DAG runs (доля успешных запусков) | Запрос 1 в `docs/dashboard_queries.sql` |
| **SLI** | `freshness_hours` по журналу пайплайна | Часы с последнего успешного `dbt_test` (запрос 2) |
| **SLI (доп.)** | Test pass rate - доля прошедших dbt-тестов | Доля успешных прогонов `dbt_test` (запрос 1 по `task_name`), точное число - в `dbt/target/run_results.json` |
| **SLI (доп.)** | MTTR - среднее время восстановления после сбоя | Среднее время от `failed`-запуска до следующего успешного запуска |

Формулы:

```text
pipeline success rate = успешные запуски / все запуски * 100%
freshness_hours       = (NOW() - last_success_at) в часах
test pass rate        = PASS / (PASS + FAIL + ERROR) * 100%
MTTR                  = среднее(next_success_at - failed_at)
volume ratio          = row_count / baseline (норма >= 0.2)
```

### Бюджет ошибок

SLO 99% в месяц - это бюджет ошибок 1%. При ежедневном запуске (~30 запусков
в месяц) допустимо меньше одного сбоя в месяц: практически **1 упавший запуск
уже съедает бюджет**. После исчерпания бюджета - разбор причины, заморозка
рискованных изменений и план восстановления.

## 3. Запросы для дашборда (задание A)

Готовые SQL-запросы для Grafana / Metabase / Superset лежат в
[`docs/dashboard_queries.sql`](dashboard_queries.sql):

1. доля успешных запусков за 30 дней (SLI success rate / SLO 99%);
2. `freshness_hours` последнего успешного завершения (SLI freshness);
3. последние провалы с `error_message` (разбор инцидентов);
4. объём загрузок `row_count` по запускам (контроль volume anomaly).

Панели дашборда:

- **Stat**: success rate за 30 дней (порог: зелёный ≥ 99%, красный < 99%);
- **Gauge/Stat**: freshness_hours (зелёный ≤ 24 ч, жёлтый 24-48 ч, красный > 48 ч);
- **Table**: последние failed-строки журнала;
- **Time series**: `row_count` по задачам-загрузчикам.

## 4. Алерты (задание D)

| Severity | Когда | Что делать |
|---|---|---|
| **P1** | Задача упала после всех повторов; упал `dbt_test`; данные устарели (freshness stale); витрина не готова к 08:00 (нарушение SLA) | Реагировать сразу: дежурный, разбор логов, перезапуск pipeline/runbook |
| **P3** | Аномалия объёма: `row_count < 0.2 * baseline` (данные не искажены, но объём подозрительно мал) | Pipeline остановлен до публикации; проверить источник и файл, перезапустить |

Реализация в учебном проекте:

- `dag_orchestrator.py` печатает `ALERT: ...` и пишет строку с severity и UTC-временем
  в `monitoring/last_alert.txt` (файл хранит последний алерт, история - в журнале);
- код возврата оркестратора 1 - сигнал CI/планировщику, что запуск провален;
- severity: `P1` - упавшая задача / `dbt_test`, `P3` - аномалия объёма.

В Prod-эксплуатации эти же события отправляются через:

- Airflow `on_failure_callback` → email/Slack webhook при failed DAG;
- Grafana alert по запросам 1-2 (success rate, freshness_hours);
- при недоступности метрики freshness дольше порога - отдельный алерт.

## 5. Ограничения и честные допущения

- Модель `core.fact_orders` и три витрины MART реализованы. По SLA данные за вчера в
  `mart.mart_sales_daily` должны быть готовы к 08:00 МСК. Запрос 2 использует
  время последнего успешного `dbt_test` как косвенный показатель. Для проверки
  срока и полноты нужны время сборки витрины и сверка заказов за вчера с источником.
- Freshness RAW-источников проверяется отдельно командой `dbt source freshness`
  (лаба 6) и в `meta.ingestion_log` не пишется.
- `meta.ingestion_log` хранит результат задачи, а не отдельные dbt-тесты.
  Точный per-test pass rate берётся из `dbt/target/run_results.json`.
- Алерты локальные: консоль + файл `monitoring/last_alert.txt`, без реальной
  отправки email/Slack и без подключённого Grafana.
- `monitoring/last_alert.txt` - runtime-файл, он в `.gitignore` и не коммитится.
