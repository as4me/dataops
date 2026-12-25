-- Валидность: сумма возврата не может быть отрицательной.
SELECT
    return_id,
    refund_amount
FROM {{ ref('stg_returns') }}
WHERE refund_amount < 0