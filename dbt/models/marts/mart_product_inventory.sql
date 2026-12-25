{{ config(materialized='table', schema='mart') }}

SELECT
    product_id,
    product_name,
    price,
    stock,
    rating,
    availability_status,
    price * stock AS inventory_value,
    CASE
        WHEN stock IS NULL THEN 'Unknown'
        WHEN stock = 0 THEN 'Out of stock'
        WHEN stock < 10 THEN 'Low stock'
        ELSE 'In stock'
    END AS stock_status
FROM {{ ref('stg_inventory') }}