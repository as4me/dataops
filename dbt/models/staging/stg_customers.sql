-- STAGING: клиенты из последнего снимка RAW.
-- Логика та же, что у заказов: берём только последний batch_id,
-- иначе строки разных дней смешаются и unique(customer_id) упадёт.
WITH latest_snapshot AS (
    SELECT *
    FROM {{ source('raw', 'raw_customers') }}
    WHERE batch_id = (SELECT MAX(batch_id) FROM {{ source('raw', 'raw_customers') }})
)

SELECT
    customer_id,
    customer_unique_id,
    customer_zip_code_prefix AS zip_code_prefix,
    customer_city AS city,
    customer_state AS state
FROM latest_snapshot