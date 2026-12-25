WITH latest_snapshot AS (
    SELECT *
    FROM {{ source('raw', 'raw_inventory') }}
    WHERE batch_id = (
        SELECT MAX(batch_id)
        FROM {{ source('raw', 'raw_inventory') }}
    )
)

SELECT
    product_id,
    title AS product_name,
    price,
    stock,
    rating,
    availability_status
FROM latest_snapshot