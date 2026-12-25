-- STAGING: преобразование RAW -> stg.
-- RAW хранит снимки ops по батчам (batch_id = дата запуска), поэтому
-- берём только последний снимок: иначе строки разных дней смешаются
-- и тест unique(order_id) упадёт на дублях.
WITH latest_snapshot AS (
    SELECT *
    FROM {{ source('raw', 'raw_orders') }}
    WHERE batch_id = (SELECT MAX(batch_id) FROM {{ source('raw', 'raw_orders') }})
)

SELECT
    order_id,
    customer_id,
    order_status,
    CAST(order_purchase_timestamp AS TIMESTAMP) AS purchased_at,
    CAST(order_approved_at AS TIMESTAMP) AS approved_at,
    CAST(order_delivered_carrier_date AS TIMESTAMP) AS delivered_carrier_at,
    CAST(order_delivered_customer_date AS TIMESTAMP) AS delivered_customer_at,
    CAST(order_estimated_delivery_date AS TIMESTAMP) AS estimated_delivery_at
FROM latest_snapshot
