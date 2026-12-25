{{ config(materialized='table', schema='core') }}

SELECT
    order_id,
    customer_id,
    order_status,
    purchased_at,
    CAST(purchased_at AS DATE) AS order_date,
    approved_at,
    delivered_customer_at
FROM {{ ref('stg_orders') }}