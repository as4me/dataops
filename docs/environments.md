# Окружения проекта

Документ описывает, где и на каких данных запускается pipeline `ecommerce_daily`,
чем окружения отличаются и что происходит после merge в `main`.

## Сводная таблица

| Env | Как поднять | Данные | Деплой |
|---|---|---|---|
| **Dev** | `docker compose up -d` + `sql/init_ops.sql`, `sql/init_raw.sql`; dbt-профиль из `dbt/profiles.yml.example` | sample Olist: 200 customers / 200 orders, 10 CSV с возвратами, DummyJSON | вручную, разработчик запускает `dag_orchestrator.py` |
| **CI** | GitHub Actions, job `dbt-checks`; PostgreSQL 16 поднимается как service container | те же sample-файлы из репозитория + фикстуры `returns_2017-04-02.csv` и `inventory_sample.csv`; внешний API не вызывается | автоматически на каждый Pull Request в `main` |
| **Prod** | целевое окружение: managed PostgreSQL, полный датасет Olist и ежедневные файлы; в рамках лабы не развёрнуто | полные данные, ежедневные батчи | после merge в `main`, по runbook, с проверкой CI |

## Dev

Как поднять:

```powershell
docker compose up -d
Get-Content -Raw sql/init_ops.sql | docker compose exec -T postgres psql -v ON_ERROR_STOP=1 -U dataops -d shop
Get-Content -Raw sql/init_raw.sql  | docker compose exec -T postgres psql -v ON_ERROR_STOP=1 -U dataops -d shop
Copy-Item dbt/profiles.yml.example dbt/profiles.yml
```

Данные: sample из `data/samples/` (по 200 строк), возвраты из
`data/returns/incoming/`, товары из DummyJSON.

Запуск:

```powershell
python dag_orchestrator.py --date 2017-04-02
```

Пароль и параметры подключения берутся из `.env` (файл в `.gitignore`).
Dev - единственное окружение, где разработчик может менять данные вручную.

## CI

Где: GitHub Actions, workflow `.github/workflows/ci.yml`, триггер
`pull_request` в `main`.

Два job:

1. `python-checks` - установка `requirements.txt`, проверка синтаксиса
   (`compileall`) и `pytest`.
2. `dbt-checks` - зависит от `python-checks`, поднимает PostgreSQL 16 как
   service container, создаёт схемы `ops` и `raw`, загружает sample-данные,
   выполняет проверки RAW, затем `dbt parse`, `dbt compile`, `dbt run`,
   `dbt test`.

Данные в CI детерминированные:

- `ops.customers` и `ops.orders` - из `data/samples/*.csv`;
- возвраты - `data/returns/incoming/returns_2017-04-02.csv`;
- товары - `data/samples/inventory_sample.csv` (фикстура, а не DummyJSON,
  чтобы CI не зависел от внешнего API).

Секреты: в CI используется временный пароль `ci_password` только для
service container. Пароли Dev/Prod в репозиторий не попадают; `dbt/profiles.yml`
генерируется из переменных окружения.

Деплой: автоматически при открытии/обновлении Pull Request. Merge разрешён
только после зелёного CI (branch protection желателен).

## Prod

Целевая схема (в лабе не развёрнута):

- managed PostgreSQL с полным датасетом Olist;
- ежедневный запуск ingestion: снимок `ops`, файлы возвратов, DummyJSON;
- dbt запускается после успешной загрузки RAW;
- доступ только через секреты CI/CD, ручные правки данных запрещены.

Отличия от Dev/CI:

| Параметр | Dev | CI | Prod |
|---|---|---|---|
| База | локальный Docker | service container | managed PostgreSQL |
| Данные | sample | sample + фикстуры | полные |
| Внешний API | да | нет (фикстура) | да |
| Запуск | вручную | на PR | после merge, по расписанию |
| Секреты | `.env` | временный пароль job | хранилище секретов |

## Что деплоится при merge в `main`

При merge в `main` в целевую ветку попадают **артефакты кода**, а не данные:

- DAG и ingestion: `dag_orchestrator.py`, `ingestion/*.py`, `scripts/*.py`;
- dbt-проект: `dbt/models/**` (сейчас `stg_orders`, `stg_customers`, `stg_returns`),
  `dbt/models/sources.yml`, тесты в `schema.yml` и `dbt/tests/**`;
- SQL-инициализация: `sql/init_ops.sql`, `sql/init_raw.sql`;
- документация: `docs/**`, `README.md`.

Не деплоится:

- `.env` и `dbt/profiles.yml` - секреты и локальные настройки;
- `data/returns/incoming/**` - ежедневные данные, они приходят в Prod отдельно;
- `dbt/target/`, `dbt/logs/` - артефакты сборки.

Порядок после merge:

1. CI на PR зелёный, PR смержен.
2. В Prod обновляется код (pull/reset до `main`).
3. Запускается ingestion за нужную дату.
4. Выполняются `raw_quality_check`, `dbt run`, `dbt test`.
5. При ошибке - [rollback runbook](runbooks/rollback.md).

Автоматического деплоя в Prod в рамках лабы нет: шаги 2-4 выполняются
по runbook вручную. Это осознанное ограничение, а не скрытая автоматизация.
