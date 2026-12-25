# Лабораторная №8 · Задание A. Откуда берётся число заказов за день

**orders_count** показывает, сколько заказов покупатели оформили в конкретную дату. Каждый заказ учитывается один раз независимо от статуса. В [витрине mart_sales_daily](../dbt/models/marts/mart_sales_daily.sql) одна строка соответствует одному дню, когда были заказы.

Например, 3 августа 2018 года три покупателя оформили три заказа. Два из этих заказов получили статус `delivered`. В витрине за эту дату `orders_count = 3`, а `delivered_orders_count = 2`. Обе метрики относятся к дате оформления.

## Путь от источника до витрины

```text
ops.orders    → raw.raw_orders    → staging.stg_orders → core.fact_orders ─┐
                                                                          ├→ mart.mart_sales_daily
ops.customers → raw.raw_customers → staging.stg_customers ─────────────────┘
```

| Этап | Что происходит |
| --- | --- |
| OPS | PostgreSQL хранит заказы и клиентов. Заказ определяется по `order_id`, а ссылка на клиента хранится в `customer_id`. |
| Загрузка и RAW | [Загрузчик](../ingestion/load_ops_snapshot.py) переносит снимки обеих таблиц в RAW и отмечает партию полем `batch_id`. |
| STAGING | [stg_orders](../dbt/models/staging/stg_orders.sql) и [stg_customers](../dbt/models/staging/stg_customers.sql) выбирают последний снимок каждой таблицы по максимальному `batch_id`. Так один заказ из нескольких снимков не попадёт в расчёт несколько раз. Время оформления приводится к типу timestamp и получает имя `purchased_at`. |
| CORE | [fact_orders](../dbt/models/core/fact_orders.sql) сохраняет одну строку на заказ. Выражение `CAST(purchased_at AS DATE)` выделяет дату `order_date`, чтобы заказы, оформленные в разное время одного дня, попали в одну группу. |
| MART | По `customer_id` к заказам присоединяются клиенты. Затем `GROUP BY` формирует группы по дате оформления, а `COUNT(*)` считает строки каждой группы. |

## Граф зависимостей dbt

![Две ветки от raw_orders и raw_customers до mart_sales_daily](images/lineage_orders.png)

Граф показывает зависимости моделей через `source()` и `ref()`. Он начинается с RAW, потому что данные из OPS переносит отдельный Python-скрипт. Верхняя ветка даёт заказы для расчёта `orders_count`. Нижняя добавляет `customer_unique_id` для подсчёта уникальных покупателей.

## Расчёт в PostgreSQL

```sql
SELECT
    o.order_date,
    COUNT(*) AS orders_count,
    COUNT(DISTINCT c.customer_unique_id) AS customers_count,
    COUNT(*) FILTER (WHERE o.order_status = 'delivered')
        AS delivered_orders_count
FROM core.fact_orders AS o
LEFT JOIN staging.stg_customers AS c
    ON o.customer_id = c.customer_id
GROUP BY o.order_date;
```

`LEFT JOIN` сохраняет заказ даже при отсутствии клиента. Для правильного подсчёта заказов важно, чтобы одному `customer_id` соответствовала максимум одна строка в `stg_customers`. Иначе соединение размножит строки. Уникальность ключа проверяет [тест dbt](../dbt/models/staging/schema.yml).

## Проверка на учебной выборке

```sql
SELECT COUNT(*) AS orders_in_core,
       COUNT(DISTINCT order_date) AS days_in_core
FROM core.fact_orders;

SELECT SUM(orders_count) AS orders_in_mart,
       COUNT(*) AS days_in_mart,
       SUM(delivered_orders_count) AS delivered
FROM mart.mart_sales_daily;
```

В CORE было 200 заказов за 164 разные даты. В MART получилось 164 строки, сумма дневных значений составила 200 заказов, из них 194 со статусом `delivered`. После соединения и группировки итоговое число заказов сохранилось.

## Как открыть граф

Из корня проекта выполнить команды по очереди.

```cmd
dbt docs generate --project-dir dbt --profiles-dir dbt
dbt docs serve --project-dir dbt --profiles-dir dbt --host 127.0.0.1 --port 8081
```

Открыть [граф витрины](http://127.0.0.1:8081/#!/model/model.shop_dbt.mart_sales_daily?g_v=1&g_i=%2Bmart_sales_daily%2B) при работающем сервере. В поле `--select` используется `+mart_sales_daily+`.
