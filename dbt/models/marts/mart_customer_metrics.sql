{{ config(materialized='table', schema='mart') }}

SELECT
    c.customer_unique_id,
    COUNT(*) AS orders_count,
    COUNT(*) FILTER (WHERE o.order_status = 'delivered')
        AS delivered_orders_count,
    MIN(o.order_date) AS first_order_date,
    MAX(o.order_date) AS last_order_date
FROM {{ ref('fact_orders') }} AS o
INNER JOIN {{ ref('stg_customers') }} AS c
    ON o.customer_id = c.customer_id
GROUP BY c.customer_unique_id