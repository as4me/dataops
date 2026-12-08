# Data Quality: матрица тестов

Документ закрывает задание A практики 6: какие проверки качества есть в проекте,
какое измерение качества они закрывают и каким инструментом реализованы.

## Матрица тестов

| # | Тест | Измерение | Модель / таблица | Инструмент |
|---|------|-----------|------------------|------------|
| 1 | `order_id` not_null | Completeness | stg_orders | dbt generic |
| 2 | `customer_id` not_null | Completeness | stg_customers | dbt generic |
| 3 | `return_id` not_null | Completeness | stg_returns | dbt generic |
| 4 | `order_id` unique | Uniqueness | stg_orders | dbt generic |
| 5 | `customer_id` unique | Uniqueness | stg_customers | dbt generic |
| 6 | `return_id` unique | Uniqueness | stg_returns | dbt generic |
| 7 | orders.customer_id → customers.customer_id | Referential Integrity | stg_orders | dbt `relationships` |
| 8 | returns.order_id → orders.order_id | Referential Integrity | stg_returns | dbt `relationships` |
| 9 | order_status accepted values | Validity | stg_orders | dbt `accepted_values` |
| 10 | refund_amount >= 0 | Validity | stg_returns | singular SQL |
| 11 | return_date >= purchased_at | Business Rules | stg_returns + stg_orders | singular SQL |
| 12 | approved_at >= purchased_at | Business Rules | stg_orders | singular SQL |
| 13 | source freshness 24ч / 48ч | Freshness | raw.raw_orders, raw.raw_customers, raw.raw_returns | `dbt source freshness` |

Итого: **13 проверок, 6 измерений качества.**

## Измерения качества

- **Completeness** — нет ли пустых обязательных полей.
- **Uniqueness** — нет ли дублей ключей.
- **Referential Integrity** — не ссылается ли строка на несуществующую запись.
- **Validity** — допустимые значения (статус из списка, сумма не отрицательная).
- **Freshness** — данные не устарели.
- **Business Rules** — логика предметной области (возврат не раньше заказа).

## Как запускать

```powershell
dbt test              --project-dir dbt --profiles-dir dbt
dbt source freshness  --project-dir dbt --profiles-dir dbt