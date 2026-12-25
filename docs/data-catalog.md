# Каталог данных интернет-магазина

Каталог охватывает четыре таблицы RAW и восемь моделей dbt. Владелец отвечает за качество данных и разбор сбоев. Потребитель использует данные в следующей модели, проверке или отчёте. Роли распределены для учебного проекта.

## Реестр активов

| Актив | Слой | Владелец | SLA freshness | Потребители | PII |
|---|---|---|---|---|---|
| [raw.raw_orders](../ingestion/load_ops_snapshot.py) | RAW | Инженер данных | 06:00 | stg_orders | Да, ID клиента |
| [raw.raw_customers](../ingestion/load_ops_snapshot.py) | RAW | Инженер данных | 06:00 | stg_customers | Да, ID и география |
| [raw.raw_inventory](../ingestion/load_inventory.py) | RAW | Инженер данных | 06:00 | stg_inventory | Нет |
| [raw.raw_returns](../ingestion/load_returns.py) | RAW | Инженер данных | 06:00 | stg_returns, проверки RAW | Косвенно, ID заказа |
| [staging.stg_orders](../dbt/models/staging/stg_orders.sql) | STAGING | Инженер данных | 06:30 | fact_orders, проверки связей и дат | Да, ID клиента |
| [staging.stg_customers](../dbt/models/staging/stg_customers.sql) | STAGING | Инженер данных | 06:30 | mart_sales_daily, mart_customer_metrics | Да, ID и география |
| [staging.stg_inventory](../dbt/models/staging/stg_inventory.sql) | STAGING | Инженер данных | 06:30 | mart_product_inventory | Нет |
| [staging.stg_returns](../dbt/models/staging/stg_returns.sql) | STAGING | Инженер данных | 06:30 | Тесты сумм, дат и связей возвратов | Косвенно, ID заказа |
| [core.fact_orders](../dbt/models/core/fact_orders.sql) | CORE | Инженер данных | 07:00 | mart_sales_daily, mart_customer_metrics | Да, ID клиента |
| [mart.mart_sales_daily](../dbt/models/marts/mart_sales_daily.sql) | MART | Аналитик продаж | 08:00 | Руководитель продаж | Нет, агрегаты по дням |
| [mart.mart_customer_metrics](../dbt/models/marts/mart_customer_metrics.sql) | MART | Аналитик клиентов | 08:00 | Аналитики с допуском к клиентским данным | Да, ID покупателя |
| [mart.mart_product_inventory](../dbt/models/marts/mart_product_inventory.sql) | MART | Аналитик запасов | 08:00 | Менеджер по закупкам | Нет |

## Как читать сроки

Время указано по Москве для ежедневного цикла. По [SLA проекта](slo.md) данные о продажах за предыдущий день должны быть готовы в `mart_sales_daily` к 08:00. Остальные сроки предложены для планирования загрузки и проверки данных. В учебной среде запуск ручной.

Отдельно [dbt source freshness](../dbt/models/sources.yml) проверяет время последней загрузки четырёх таблиц RAW по `ingestion_timestamp`. При возрасте свыше 24 часов выдаётся предупреждение, свыше 48 часов - ошибка. Свежая загрузка исторического файла сама по себе не подтверждает наличие вчерашних продаж.

## Пример разбора сбоя

Если число заказов за день неожиданно упало, аналитик продаж сверяет `orders_count` с числом строк за ту же дату в `core.fact_orders`. Если расхождение начинается раньше, инженер данных проверяет снимок `raw.raw_orders` и статус `load_ops_snapshot` в журнале `meta.ingestion_log`. Полная цепочка показана в [отчёте о происхождении показателя](lineage.md).

PII обозначает сведения, по которым можно выделить покупателя или связать записи о нём. Идентификаторы заказов считаем косвенными, поскольку через заказ можно найти клиента. Правила работы с ними описаны в [политике доступа](access-policy.md).
