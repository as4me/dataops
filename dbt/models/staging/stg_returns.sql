-- STAGING: возвраты из файловых батчей.
-- Возвраты копятся по датам, поэтому берём не только последний батч,
-- а последнюю версию каждого return_id (на случай перезалива).
WITH ranked AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY return_id
            ORDER BY batch_id DESC, ingestion_timestamp DESC
        ) AS rn
    FROM {{ source('raw', 'raw_returns') }}
)

SELECT
    return_id,
    order_id,
    CAST(return_date AS TIMESTAMP) AS return_date,
    return_reason,
    refund_amount
FROM ranked
WHERE rn = 1