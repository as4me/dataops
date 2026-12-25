# Архитектура интернет-магазина

## Поток данных после лабораторной №8

Три загрузчика на Python записывают данные в RAW. С этого слоя начинаются зависимости dbt. Стрелки показывают, откуда каждая модель читает данные.

```mermaid
flowchart LR
    OPS["PostgreSQL ops"] --> L["load_ops_snapshot"]
    L --> O["raw_orders"] --> SO["stg_orders"] --> F["core.fact_orders"]
    L --> C["raw_customers"] --> SC["stg_customers"]
    F --> D["mart_sales_daily"]
    SC --> D
    F --> M["mart_customer_metrics"]
    SC --> M
    API["DummyJSON"] --> LI["load_inventory"] --> I["raw_inventory"] --> SI["stg_inventory"] --> P["mart_product_inventory"]
    CSV["CSV возвратов"] --> LR["load_returns"] --> R["raw_returns"] --> SR["stg_returns"]
```

| Слой | Статус | Назначение |
|---|---|---|
| Источники | готово | PostgreSQL хранит заказы и клиентов, API поставляет товары, CSV содержит возвраты |
| Ingestion | готово | [Загрузчики](../ingestion/) переносят партии данных в RAW |
| RAW | готово | [Четыре таблицы](../sql/init_raw.sql) хранят данные источников и метаданные загрузки |
| STAGING | готово | [Четыре представления](../dbt/models/staging/) выбирают снимки заказов, клиентов и товаров, а также последнюю версию каждого возврата |
| CORE | готово | [fact_orders](../dbt/models/core/fact_orders.sql) хранит одну строку на заказ и выделяет дату оформления |
| MART | готово | [Три витрины](../dbt/models/marts/schema.yml) показывают статистику по дням, активность покупателей и остатки товаров |
| BI | в плане | Подключить дашборды к витринам |

В проекте 8 моделей dbt и 31 тест данных. Из них 16 проверяют STAGING, ещё 15 проверяют MART. Возвраты участвуют в проверках качества. Для расчёта остатков товаров используется отдельная ветка данных из API.

[Путь показателя orders_count](lineage.md) · [Каталог данных](data-catalog.md) · [Правила доступа](access-policy.md)

## Запуск пайплайна

В учебном окружении [оркестратор](../dag_orchestrator.py) запускают вручную за выбранную дату.

```text
load_ops_snapshot → load_api_inventory → load_returns
    → raw_quality_check → dbt_run → dbt_test
```

- при ошибке задача повторяется (по умолчанию 2 повтора);
- на каждую попытку задан timeout;
- при окончательной ошибке pipeline останавливается с кодом 1;
- каждый шаг пишет строки в лог.

## Development pipeline

1. Создать ветку от `main` (например, `feature/stg-orders`).
2. Внести изменения и сделать коммиты.
3. Push ветки и Pull Request в `main`.
4. Проверить diff, при необходимости исправить.
5. Merge после проверки.

## Environment pipeline

| Окружение | Данные | Что происходит |
|---|---|---|
| DEV | sample 200 строк | разработка и ручные запуски скриптов |
| CI | sample | GitHub Actions: `python-checks` + `dbt-checks` (freshness, parse, compile, run, test) |
| PROD (план) | полный Olist | Ежедневный запуск и обновление витрин. Отдельный стенд пока не развёрнут. |
