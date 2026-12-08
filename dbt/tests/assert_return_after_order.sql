-- Бизнес-правило: возврат не может быть оформлен раньше покупки заказа.
SELECT
    r.return_id,
    r.return_date,
    o.purchased_at
FROM {{ ref('stg_returns') }} AS r
INNER JOIN {{ ref('stg_orders') }} AS o
    ON r.order_id = o.order_id
WHERE r.return_date < o.purchased_at