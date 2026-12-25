{{ config(materialized='table', schema='mart') }}

SELECT
    o.order_date,
    COUNT(*) AS orders_count,
    COUNT(DISTINCT c.customer_unique_id) AS customers_count,
    COUNT(*) FILTER (WHERE o.order_status = 'delivered')
        AS delivered_orders_count
FROM {{ ref('fact_orders') }} AS o
LEFT JOIN {{ ref('stg_customers') }} AS c
    ON o.customer_id = c.customer_id
GROUP BY o.order_date