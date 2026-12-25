# DataOps Labs 1-8 - учебный E-commerce pipeline

Учебный проект по дисциплине **«Основы DataOps»**. Репозиторий является форком
курса [as4me/dataops](https://github.com/as4me/dataops); материалы лекций и практик
лежат в папках `lectures/` и `practices/`, а код проекта - в корне репозитория.

Студент: [linzaiq-afk](https://github.com/linzaiq-afk)

---

## Что сделано

| Лаба | Тема | Результат |
|---|---|---|
| 2 | Жизненный цикл данных, Docker и PostgreSQL | 3 источника, схема слоёв, sample-данные Olist, PostgreSQL 16, схема `ops` |
| 3 | Data Pipelines и оркестрация | идемпотентная загрузка returns, загрузчики API и ops, генератор CSV, оркестратор с retry/timeout |
| 4 | Data as Code и Git | dbt-проект, `source()`/`stg_orders`, описания колонок, issue #3, schema change drill |
| 5 | CI/CD | GitHub Actions на PR: `python-checks` + `dbt-checks` с PostgreSQL 16, sample-данными и запуском `dbt run/test` |
| 6 | Data Quality | 16 dbt-тестов, 6 измерений качества, freshness 24/48ч, демо orphan FK и устаревших данных |
| 7 | Monitoring и Observability | журнал `meta.ingestion_log`, SLA/SLO/SLI в `docs/slo.md`, 5 SQL-запросов для дашборда, volume anomaly < 20% baseline, P1/P3 алерты в консоль и `monitoring/last_alert.txt` |
| 8 | Metadata, Lineage и Governance | 3 витрины, граф зависимостей, [каталог данных](docs/data-catalog.md) и [политика доступа](docs/access-policy.md) |

---

## Архитектура

```text
Sources ──► Ingestion ──► RAW ──► STAGING ──► CORE ──► MART ──► BI
```

```mermaid
flowchart LR
    A["PostgreSQL ops<br/>customers, orders"] --> D["ingestion/load_ops_snapshot.py"]
    B["DummyJSON API<br/>products"] --> E["ingestion/load_inventory.py"]
    C["Returns CSV<br/>returns_YYYY-MM-DD.csv"] --> F["ingestion/load_returns.py"]
    D --> R["RAW<br/>raw_customers, raw_orders"]
    E --> R2["RAW<br/>raw_inventory"]
    F --> R3["RAW<br/>raw_returns"]
    R --> O["stg_orders"]
    R --> C1["stg_customers"]
    R2 --> I["stg_inventory"]
    R3 --> T["stg_returns"]
    O --> F1["core.fact_orders"]
    F1 --> M1["mart_sales_daily"]
    C1 --> M1
    F1 --> M2["mart_customer_metrics"]
    C1 --> M2
    I --> M3["mart_product_inventory"]
```

Подробно: [docs/architecture.md](docs/architecture.md).

---

## Технологический стек

- **Python 3.10+** - ingestion и оркестратор;
- **PostgreSQL 16** - операционная БД `ops` и слой `raw`;
- **Docker Compose** - воспроизводимый запуск PostgreSQL;
- **dbt Core + dbt-postgres** - трансформации и документация моделей;
- **Git / GitHub** - ветки, коммиты, Pull Request, история изменений.

---

## Структура репозитория

```text
.
├── data/
│   ├── samples/              # sample Olist: customers, orders (по 200 строк)
│   └── returns/incoming/     # сгенерированные CSV с возвратами
├── dbt/
│   ├── dbt_project.yml
│   ├── profiles.yml.example  # шаблон подключения (profiles.yml в gitignore)
│   ├── models/
│   │   ├── sources.yml
│   │   ├── staging/          # заказы, клиенты, товары и возвраты
│   │   ├── core/             # fact_orders.sql
│   │   └── marts/            # 3 витрины и schema.yml
│   ├── macros/               # generate_schema_name.sql
│   └── tests/                # singular-тесты dbt
│       ├── assert_return_after_order.sql
│       ├── assert_refund_amount_positive.sql
│       └── assert_approved_after_purchase.sql
├── docs/                     # ТЗ, архитектура, отчёты по лабам, защита
├── ingestion/
│   ├── db.py                 # общие настройки подключения
│   ├── observability.py      # журнал запусков, volume anomaly, алерты
│   ├── load_ops_snapshot.py  # PostgreSQL ops → RAW
│   ├── load_inventory.py     # DummyJSON → RAW
│   └── load_returns.py       # CSV → RAW (идемпотентно)
├── lectures/                 # материалы курса
├── practices/                # материалы курса
├── scripts/
│   ├── generate_returns.py   # генератор CSV возвратов
│   └── raw_quality_check.py  # проверки RAW перед dbt
├── sql/
│   ├── init_ops.sql          # схема ops + customers/orders
│   ├── init_raw.sql          # схема raw + raw_* таблицы
│   └── init_meta.sql         # схема meta + ingestion_log (мониторинг)
├── dag_orchestrator.py       # оркестратор pipeline (замена Airflow)
├── monitoring/               # runtime-алерты (last_alert.txt, в gitignore)
├── docker-compose.yml
├── requirements.txt
└── README.md
```

---

## Быстрый старт

### 1. Зависимости

```powershell
python -m pip install -r requirements.txt
```

### 2. Переменные окружения

```powershell
Copy-Item .env.example .env
# откройте .env и задайте свой POSTGRES_PASSWORD
```

`.env` находится в `.gitignore` и не попадает в репозиторий.

### 3. PostgreSQL

```powershell
docker compose up -d
docker compose ps
```

При **первом** запуске (пустой volume) PostgreSQL автоматически выполнит
`sql/init_ops.sql`, `sql/init_raw.sql` и `sql/init_meta.sql` и создаст схемы
`ops`, `raw` и `meta`.

Если контейнер уже был создан раньше, примените скрипты вручную:

```powershell
Get-Content -Raw sql/init_ops.sql | docker compose exec -T postgres psql -v ON_ERROR_STOP=1 -U dataops -d shop
Get-Content -Raw sql/init_raw.sql | docker compose exec -T postgres psql -v ON_ERROR_STOP=1 -U dataops -d shop
Get-Content -Raw sql/init_meta.sql | docker compose exec -T postgres psql -v ON_ERROR_STOP=1 -U dataops -d shop
```

Если вы поменяли `POSTGRES_PASSWORD` после первого запуска, старый пароль остался
в volume. Для чистого перезапуска (данные будут удалены):

```powershell
docker compose down -v
docker compose up -d
# затем заново загрузите sample-данные из шага 4
```

### 4. Загрузка sample-данных Olist (лаба 2)

```powershell
docker compose cp data/samples/customers_sample.csv postgres:/tmp/customers_sample.csv
docker compose cp data/samples/orders_sample.csv postgres:/tmp/orders_sample.csv
docker compose exec postgres psql -U dataops -d shop -c "COPY ops.customers FROM '/tmp/customers_sample.csv' WITH (FORMAT csv, HEADER true);"
docker compose exec postgres psql -U dataops -d shop -c "COPY ops.orders FROM '/tmp/orders_sample.csv' WITH (FORMAT csv, HEADER true);"
```

Проверка:

```powershell
docker compose exec postgres psql -U dataops -d shop -c "SELECT COUNT(*) FROM ops.customers;"
docker compose exec postgres psql -U dataops -d shop -c "SELECT COUNT(*) FROM ops.orders;"
docker compose exec postgres psql -U dataops -d shop -c "SELECT COUNT(*) FROM ops.orders o JOIN ops.customers c ON o.customer_id = c.customer_id;"
```

Ожидаемый результат: по 200 строк и 200 совпадений по JOIN.

---

## Лаба 3: ingestion и оркестрация

### Генерация CSV с возвратами

```powershell
python scripts/generate_returns.py
```

### Идемпотентная загрузка

```powershell
python ingestion/load_returns.py --date 2017-04-02
python ingestion/load_returns.py --date 2017-04-02   # повторно
docker compose exec postgres psql -U dataops -d shop -c "SELECT batch_id, COUNT(*) FROM raw.raw_returns GROUP BY batch_id;"
```

Количество строк за `returns_2017-04-02` не удваивается: перед вставкой строки
этого `batch_id` удаляются.

### Проверки RAW

```powershell
python scripts/raw_quality_check.py
```

### Весь pipeline одной командой

```powershell
python dag_orchestrator.py --date 2017-04-02
```

Шаги: `load_ops_snapshot → load_api_inventory → load_returns →
raw_quality_check → dbt_run → dbt_test`. У каждой задачи есть retry (2 повтора)
и timeout; при окончательной ошибке pipeline останавливается.

### Демонстрация сбоя

```powershell
python ingestion/load_returns.py --date 2099-01-01
```

Скрипт завершится с ошибкой «файл не найден», а оркестратор остановит pipeline.
После возврата корректной даты повторный запуск проходит без дублей.

---

## Лаба 4: dbt и Git

### Настройка dbt

```powershell
Copy-Item dbt/profiles.yml.example dbt/profiles.yml
# при необходимости поправьте host/port; пароль и порт берутся из .env
$env:POSTGRES_PASSWORD = (Get-Content .env | Where-Object { $_ -match '^POSTGRES_PASSWORD=' }) -replace '^POSTGRES_PASSWORD=', ''
$env:POSTGRES_PORT = (Get-Content .env | Where-Object { $_ -match '^POSTGRES_PORT=' }) -replace '^POSTGRES_PORT=', ''
```

Если порт `5432` занят локальным PostgreSQL, укажите в `.env`
`POSTGRES_PORT=5433`: docker-compose и `dbt/profiles.yml.example` читают
это значение автоматически.

`dbt/profiles.yml` в `.gitignore`, потому что содержит параметры подключения.

### Запуск моделей

```powershell
dbt debug --project-dir dbt --profiles-dir dbt
dbt run --project-dir dbt --profiles-dir dbt --select stg_orders
dbt test --project-dir dbt --profiles-dir dbt --select stg_orders
```

Модель `stg_orders` читает `source('raw', 'raw_orders')`, берёт последний снимок
(`batch_id = max(batch_id)`), приводит типы и переименовывает поля.
Описания модели и колонок - в `dbt/models/staging/schema.yml`.

### Git-история лабы 4

- Issue: [#3 Add stg_orders](https://github.com/linzaiq-afk/dataops/issues/3)
- Ветка: `lab-04`
- Коммит: `854ae52 feat: add dbt project, staging model, and complete schema change drill`

### Schema change drill

Сценарий: в источнике переименовали поле, старая модель падает с ошибкой
«column does not exist». Порядок действий:

1. зафиксировать ошибку (`dbt run`);
2. найти модель и колонку, которая сломалась;
3. исправить `stg_orders.sql` в отдельной ветке;
4. проверить `dbt run` и `dbt test`;
5. сделать коммит и merge в `main`.

---

## Лаба 5: CI/CD

Workflow: [`.github/workflows/ci.yml`](.github/workflows/ci.yml).
Запускается на каждый Pull Request в `main`.

Два job:

1. **`python-checks`** - установка `requirements.txt`, проверка синтаксиса
   (`python -m compileall`) и `pytest`.
2. **`dbt-checks`** - запускается после `python-checks`, поднимает
   PostgreSQL 16 как service container, создаёт схемы `ops`/`raw`,
   загружает sample-данные и фикстуры, выполняет `raw_quality_check`,
   затем `dbt source freshness`, `dbt parse`, `dbt compile`, `dbt run`, `dbt test`.

CI не вызывает DummyJSON: товары берутся из
`data/samples/inventory_sample.csv`, возвраты - из
`data/returns/incoming/returns_2017-04-02.csv`. Ошибки не глотаются:
`|| true` в workflow нет.

Локальный запуск проверок:

```powershell
pip install -r requirements.txt
python -m compileall -q ingestion scripts tests dag_orchestrator.py
pytest -q
```

Документация:

- [Окружения Dev/CI/Prod](docs/environments.md);
- [Runbook отката](docs/runbooks/rollback.md).

После merge в `main` обновляется код DAG/ingestion/dbt. Полный деплой в Prod
в рамках лабы выполняется по runbook вручную: отдельного Prod-стенда нет.

---

## Источники данных

| Источник | Тип | Что загружаем |
|---|---|---|
| Olist → PostgreSQL | РСУБД | `ops.customers`, `ops.orders` |
| DummyJSON | REST API | товары, цены, остатки, рейтинги |
| Returns CSV | файлы | возвраты по дням |

Полное описание: [docs/sources.md](docs/sources.md).
Полный датасет Olist в Git не коммитится - только sample по 200 строк.

---

## Data Quality (лаба 6)

Матрица тестов, измерения и результаты демо -
в [docs/data-quality.md](docs/data-quality.md).

- **16 dbt-тестов**: 13 generic (`not_null`, `unique`, `relationships`,
  `accepted_values`) и 3 singular;
- **6 измерений качества**: Completeness, Uniqueness, Referential Integrity,
  Validity, Business Rules, Freshness;
- **freshness**: `loaded_at_field: ingestion_timestamp`, WARN 24ч / ERROR 48ч;
- в CI добавлен отдельный шаг `dbt source freshness`;
- проверки RAW (`scripts/raw_quality_check.py`) остаются pre-dbt guard'ом.

Запуск:

```powershell
dbt run               --project-dir dbt --profiles-dir dbt
dbt test              --project-dir dbt --profiles-dir dbt
dbt source freshness  --project-dir dbt --profiles-dir dbt
```

Демонстрация срабатывания:

- **orphan FK**: заказ с несуществующим `customer_id` → тест `relationships`
  падает с «Got 1 result»; после удаления заказа - снова 16 PASS;
- **freshness**: устаревшие данные → `ERROR STALE`; отсутствующий CSV →
  `load_returns` падает, и pipeline останавливается до `dbt run`.

---

## Monitoring и Observability (лаба 7)

Документация: [SLA/SLO/SLI и алерты](docs/slo.md),
[SQL-запросы для дашборда](docs/dashboard_queries.sql).

- **`meta.ingestion_log`** - журнал шагов pipeline: `run_id`, `pipeline_name`,
  `task_name`, время старта/финиша, `duration_seconds`, `status`, `row_count`,
  `batch_id`, `source_system`, `error_message`;
- **`ingestion/observability.py`** - запись в журнал (`log_task`), baseline
  (`get_baseline`), правило аномалии объёма (`is_volume_anomaly`) и алерты
  (`write_alert`);
- **`dag_orchestrator.py`** пишет 6 строк на запуск и при ошибке задачи или
  аномалии объёма останавливает pipeline с кодом возврата 1;
- **volume anomaly**: если `row_count < 0.2 * baseline` (baseline - медиана
  последних 5 успешных запусков задачи) → задача `failed`, `P3 ALERT`,
  дальнейшие шаги не выполняются;
- **алерты**: `P1` - упавшая задача/`dbt_test` (риск нарушения SLA),
  `P3` - аномалия объёма; выводятся в консоль и в `monitoring/last_alert.txt`.

Применить схему мониторинга в существующей базе:

```powershell
Get-Content -Raw sql/init_meta.sql | docker compose exec -T postgres psql -v ON_ERROR_STOP=1 -U dataops -d shop
```

Проверить журнал:

```powershell
docker compose exec -T postgres psql -U dataops -d shop -c "SELECT run_id, task_name, status, row_count, duration_seconds, error_message FROM meta.ingestion_log ORDER BY log_id;"
```

Демо volume anomaly (урезанный CSV возвратов - только заголовок):

```powershell
Copy-Item data/returns/incoming/returns_2017-04-02.csv $env:TEMP/returns_backup.csv
Set-Content data/returns/incoming/returns_2017-04-02.csv "return_id,order_id,return_date,return_reason,refund_amount"
python dag_orchestrator.py --date 2017-04-02   # P3 ALERT, код возврата 1
Copy-Item $env:TEMP/returns_backup.csv data/returns/incoming/returns_2017-04-02.csv -Force
python dag_orchestrator.py --date 2017-04-02   # снова успешно
```

> Для локального запуска `load_api_inventory` без ожидания DummyJSON
> используется `DUMMYJSON_URL=file:///.../inventory_fixture.json`.

---

## Модели данных

В лабораторной №8 мы проследили [путь показателя orders_count](docs/lineage.md) от заказа в PostgreSQL до дневной статистики. В dbt восемь моделей. Четыре представления STAGING подготавливают заказы, клиентов, товары и возвраты. Таблица [core.fact_orders](dbt/models/core/fact_orders.sql) хранит одну строку на заказ и выделяет дату оформления из времени покупки.

### Витрины MART

| Витрина | Что означает одна строка | На какой вопрос отвечает |
|---|---|---|
| [mart_sales_daily](dbt/models/marts/mart_sales_daily.sql) | День, в который оформляли заказы | Сколько было заказов и уникальных покупателей? Сколько заказов этого дня получили статус `delivered`? |
| [mart_customer_metrics](dbt/models/marts/mart_customer_metrics.sql) | Покупатель с заказами, определённый по `customer_unique_id` | Сколько заказов оформил покупатель, сколько доставлено, когда были первый и последний заказы? |
| [mart_product_inventory](dbt/models/marts/mart_product_inventory.sql) | Товар в выбранном снимке каталога | Сколько единиц осталось, какова их стоимость по текущей цене и что заканчивается? |

Заказы и клиенты соединяются по `customer_id`. Для подсчёта разных покупателей используется `customer_unique_id`. Витрина товаров получает остатки из `stg_inventory`. Возвраты пока используются в проверках качества.

В [schema.yml](dbt/models/marts/schema.yml) описаны три витрины и 17 колонок. Тег `mart` позволяет выбрать все витрины одной командой. У клиентской витрины есть дополнительный тег `pii`. В проекте 31 тест данных dbt, из них 15 проверяют витрины.

### Как открыть dbt Docs

После загрузки RAW и настройки подключения выполнить из корня проекта в CMD. Знак `+` перед селектором включает родительские модели.

```cmd
dbt run --project-dir dbt --profiles-dir dbt --select +tag:mart
dbt test --project-dir dbt --profiles-dir dbt --select tag:mart
dbt docs generate --project-dir dbt --profiles-dir dbt
dbt docs serve --project-dir dbt --profiles-dir dbt --host 127.0.0.1 --port 8081
```

Пока сервер работает, открыть [dbt Docs](http://127.0.0.1:8081/) и выбрать **Database → shop → mart**. На странице модели доступны описания колонок, SQL и граф зависимостей. Для остановки сервера нажать Ctrl+C. Без запуска сервера можно посмотреть [скриншот графа](docs/images/lineage_orders.png).

---

## Известные ограничения

- В выборке нет позиций заказов и платежей. Стоимость остатков в витрине товаров равна `price × stock`. Выручку по этим данным рассчитать нельзя.
- Вместо Apache Airflow используется учебный оркестратор на Python
  (по условию практики 3 допускается замена с описанием перехода на Airflow).
- Отдельного Prod-стенда нет: деплой после merge описан в
  `docs/environments.md` и `docs/runbooks/rollback.md`.
- BI-дашборд пока не подключён.
- DummyJSON может отвечать дольше 30 секунд: для локальных демо используется
  JSON-фикстура через `DUMMYJSON_URL`, в CI внешний API не вызывается.
- Мониторинг локальный: Grafana/Metabase не подключены, алерты пишутся в
  консоль и `monitoring/last_alert.txt` (отправки email/Slack нет).
- Для `mart_sales_daily` установлен целевой срок 08:00 МСК. Мониторинг использует время последнего успешного `dbt_test` как косвенный показатель. Полноту продаж за вчера нужно проверять отдельно.

---

## Документация

- [Происхождение показателя orders_count](docs/lineage.md)
- [Каталог данных и владельцы](docs/data-catalog.md)
- [Политика доступа](docs/access-policy.md)
- [Техническое задание](docs/TZ.md)
- [Чеклист сдачи](docs/CHECKLIST.md)
- [Критерии оценки](docs/GRADING.md)
- [Архитектура](docs/architecture.md)
- [Источники данных](docs/sources.md)
- [Data Quality: матрица тестов](docs/data-quality.md)
- [SLA, SLO, SLI и алерты](docs/slo.md)
- [SQL-запросы для дашборда](docs/dashboard_queries.sql)
- [Окружения Dev/CI/Prod](docs/environments.md)
- [Runbook отката](docs/runbooks/rollback.md)
