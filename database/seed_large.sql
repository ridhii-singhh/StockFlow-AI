
-- ==========================================
-- StockFlow AI
-- Large-scale synthetic retail dataset
-- ==========================================

BEGIN;

-- Reproducible random generation
SELECT setseed(0.42);

-- ==========================================
-- 1. Generate 990 additional products
-- ==========================================

WITH catalog AS (
    SELECT
        n,
        ((n - 11) % 10) + 1 AS category_id
    FROM generate_series(11, 1000) AS n
)
INSERT INTO product_service.products
    (sku, name, category, price)

SELECT
    'SKU' || LPAD(n::text, 4, '0'),

    (ARRAY[
        'Wireless Headphones',
        'Office Chair',
        'Notebook Set',
        'Laptop Bag',
        'Premium Grocery Pack',
        'Cotton T-Shirt',
        'Electric Kettle',
        'Sports Equipment',
        'Skin Care Kit',
        'Car Accessory'
    ])[category_id] || ' - Model ' || n,

    (ARRAY[
        'Electronics',
        'Furniture',
        'Stationery',
        'Accessories',
        'Groceries',
        'Clothing',
        'Home Appliances',
        'Sports',
        'Personal Care',
        'Automotive'
    ])[category_id],

    ROUND(
        (CASE category_id
            WHEN 1 THEN 1000 + random() * 49000
            WHEN 2 THEN 2000 + random() * 18000
            WHEN 3 THEN 20 + random() * 480
            WHEN 4 THEN 100 + random() * 4900
            WHEN 5 THEN 50 + random() * 1950
            WHEN 6 THEN 200 + random() * 2800
            WHEN 7 THEN 500 + random() * 19500
            WHEN 8 THEN 300 + random() * 9700
            WHEN 9 THEN 100 + random() * 1900
            WHEN 10 THEN 200 + random() * 4800
        END)::numeric, 2
    )

FROM catalog
ON CONFLICT (sku) DO NOTHING;

-- ==========================================
-- 2. Generate realistic inventory
-- ==========================================

INSERT INTO inventory_service.inventory
    (sku, quantity, reorder_level)

SELECT
    sku,

    CASE
        WHEN random() < 0.05 THEN 0
        WHEN random() < 0.15
            THEN FLOOR(random() * 10)::integer
        ELSE
            FLOOR(30 + random() * 470)::integer
    END,

    FLOOR(10 + random() * 40)::integer

FROM product_service.products
ON CONFLICT (sku) DO NOTHING;

-- ==========================================
-- 3. Generate historical orders
-- ==========================================

WITH product_list AS (
    SELECT array_agg(sku ORDER BY sku) AS skus
    FROM product_service.products
),

order_samples AS (
    SELECT
        n,

        skus[
            1 + FLOOR(
                random() * cardinality(skus)
            )::integer
        ] AS sku,

        DATE '2025-12-01'
            + FLOOR(random() * 365)::integer
            AS order_date,

        random() AS status_probability,

        1 + FLOOR(random() * 5)::integer
            AS base_quantity

    FROM generate_series(1, 50000) AS n
    CROSS JOIN product_list
),

seasonal_orders AS (
    SELECT
        n,
        sku,
        order_date,
        status_probability,

        CASE
            WHEN EXTRACT(MONTH FROM order_date)
                IN (10, 11, 12)
                THEN base_quantity * 2

            WHEN EXTRACT(ISODOW FROM order_date)
                IN (6, 7)
                THEN base_quantity + 2

            ELSE base_quantity
        END AS quantity

    FROM order_samples
)

INSERT INTO order_service.orders
    (
        order_id,
        sku,
        quantity,
        total_amount,
        status,
        created_at
    )

SELECT
    1000000 + o.n,
    o.sku,
    o.quantity,
    o.quantity * p.price,

    CASE
        WHEN o.status_probability < 0.92
            THEN 'CONFIRMED'
        WHEN o.status_probability < 0.97
            THEN 'PENDING'
        ELSE 'FAILED'
    END,

    o.order_date::timestamp
        + INTERVAL '10 hours'

FROM seasonal_orders o

JOIN product_service.products p
    ON o.sku = p.sku

ON CONFLICT (order_id) DO NOTHING;

-- ==========================================
-- 4. Synchronize the order ID sequence
-- ==========================================

SELECT setval(
    pg_get_serial_sequence(
        'order_service.orders',
        'order_id'
    ),
    GREATEST(
        (SELECT MAX(order_id)
         FROM order_service.orders),
        (SELECT last_value
         FROM order_service.orders_order_id_seq)
    ),
    true
);

COMMIT;

-- ==========================================
-- 5. Verify generated records
-- ==========================================

SELECT COUNT(*) AS total_products
FROM product_service.products;

SELECT COUNT(*) AS total_inventory_records
FROM inventory_service.inventory;

SELECT COUNT(*) AS total_orders
FROM order_service.orders;
