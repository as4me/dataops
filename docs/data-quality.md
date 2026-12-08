# Data Quality: матрица тестов и результаты

Документ закрывает задания A–D практики 6: какие проверки качества есть в проекте,
какое измерение они закрывают, как запускаются и как срабатывают на дефектах.

## Матрица тестов

| # | Тест | Измерение | Модель / таблица | Инструмент |
|---|------|-----------|------------------|------------|
| 1 | `order_id` not_null | Completeness | stg_orders | dbt generic |
| 2 | `order_id` unique | Uniqueness | stg_orders | dbt generic |
| 3 | `customer_id` not_null | Completeness | stg_orders | dbt generic |
| 4 | orders.customer_id → customers.customer_id | Referential Integrity | stg_orders | dbt `relationships` |
| 5 | `order_status` accepted values | Validity | stg_orders | dbt `accepted_values` |
| 6 | `purchased_at` not_null | Completeness | stg_orders | dbt generic |
| 7 | `customer_id` not_null | Completeness | stg_customers | dbt generic |
| 8 | `customer_id` unique | Uniqueness | stg_customers | dbt generic |
| 9 | `return_id` not_null | Completeness | stg_returns | dbt generic |
| 10 | `return_id` unique | Uniqueness | stg_returns | dbt generic |
| 11 | `order_id` not_null | Completeness | stg_returns | dbt generic |
| 12 | returns.order_id → orders.order_id | Referential Integrity | stg_returns | dbt `relationships` |
| 13 | `refund_amount` not_null | Completeness | stg_returns | dbt generic |
| 14 | refund_amount >= 0 | Validity | stg_returns | singular SQL |
| 15 | return_date >= purchased_at | Business Rules | stg_returns + stg_orders | singular SQL |
| 16 | approved_at >= purchased_at | Business Rules | stg_orders | singular SQL |
| 17 | source freshness (24ч warn / 48ч error) | Freshness | raw.raw_orders, raw.raw_customers, raw.raw_returns, raw.raw_inventory | `dbt source freshness` |

Итого: **16 dbt-тестов + 4 проверки freshness**, **6 измерений качества**.

## Измерения качества

- **Completeness** — нет ли пустых обязательных полей.
- **Uniqueness** — нет ли дублей ключей.
- **Referential Integrity** — не ссылается ли строка на несуществующую запись.
- **Validity** — допустимые значения (статус из списка, сумма не отрицательная).
- **Freshness** — данные не устарели.
- **Business Rules** — логика предметной области (возврат не раньше заказа).

## Как запускать

```powershell
dbt run               --project-dir dbt --profiles-dir dbt
dbt test              --project-dir dbt --profiles-dir dbt
dbt source freshness  --project-dir dbt --profiles-dir dbt
```

## Демонстрация срабатывания

### C. Orphan FK (битая ссылка)

1. В `ops.orders` вставлен заказ с несуществующим клиентом:

   ```sql
   INSERT INTO ops.orders (order_id, customer_id, order_status, order_purchase_timestamp)
   VALUES ('DEMO_ORPHAN_ORDER', 'GHOST_CUSTOMER_999', 'delivered', '2026-12-08 10:00:00');
   ```

2. Снимок в RAW: `python ingestion/load_ops_snapshot.py --batch-id ops_2026-12-08`.
3. `dbt run`, затем `dbt test` → **PASS=15, ERROR=1**. Упал тест
   `relationships_stg_orders_customer_id__customer_id__ref_stg_customers_`,
   dbt показал «Got 1 result» — ровно заказ-призрак.
4. Заказ удалён, снимок перезалит, тесты снова **PASS=16, ERROR=0**.

### D. Freshness и отсутствующий CSV

1. Данные были загружены 26.11.2026, на момент проверки им ~12 дней →
   `dbt source freshness` дал **ERROR STALE** по всем 4 источникам.
2. Файл `data/returns/incoming/returns_2026-12-08.csv` удалён, запущен
   `python dag_orchestrator.py --date 2026-12-08`: задача `load_returns`
   упала 3 раза, pipeline остановился **до** `dbt run` и `dbt test`.
3. Файл возвращён → pipeline прошёл целиком, `PASS=16`, а
   `dbt source freshness` — **4 PASS**.

## Ограничения и принятые решения

- DummyJSON из локальной сети отвечает ~30 секунд, поэтому для демо
  использовалась локальная JSON-фикстура через `DUMMYJSON_URL=file:///...`.
  В CI внешний API не вызывается вообще: товары берутся из
  `data/samples/inventory_sample.csv`.
- Freshness проверяется отдельной командой, поэтому в CI добавлен
  шаг `dbt source freshness`.
- Пороговые значения 24/48 часов выбраны как «сутки на реагирование,
  двое — уже инцидент»; для реального Prod их надо согласовать с SLA.
