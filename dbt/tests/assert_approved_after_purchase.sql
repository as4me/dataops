-- Бизнес-правило: подтверждение заказа не раньше его оформления.
SELECT
    order_id,
    purchased_at,
    approved_at
FROM {{ ref('stg_orders') }}
WHERE approved_at IS NOT NULL
  AND approved_at < purchased_at