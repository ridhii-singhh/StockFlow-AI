
-- StockFlow AI: Database initialization

CREATE SCHEMA IF NOT EXISTS product_service;
CREATE SCHEMA IF NOT EXISTS inventory_service;
CREATE SCHEMA IF NOT EXISTS order_service;

-- Product master table
CREATE TABLE IF NOT EXISTS product_service.products (
    sku VARCHAR(30) PRIMARY KEY,
    name VARCHAR(150) NOT NULL,
    category VARCHAR(100) NOT NULL,
    price NUMERIC(12, 2) NOT NULL CHECK (price >= 0),
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

-- Inventory table
CREATE TABLE IF NOT EXISTS inventory_service.inventory (
    sku VARCHAR(30) PRIMARY KEY,
    quantity INTEGER NOT NULL DEFAULT 0 CHECK (quantity >= 0),
    reorder_level INTEGER NOT NULL DEFAULT 10
        CHECK (reorder_level >= 0),
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

-- Order table
CREATE TABLE IF NOT EXISTS order_service.orders (
    order_id BIGSERIAL PRIMARY KEY,
    sku VARCHAR(30) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    total_amount NUMERIC(12, 2) NOT NULL
        CHECK (total_amount >= 0),
    status VARCHAR(20) NOT NULL DEFAULT 'PENDING'
        CHECK (status IN ('PENDING', 'CONFIRMED', 'FAILED')),
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

-- Initial sample products
INSERT INTO product_service.products
    (sku, name, category, price)
VALUES
    ('SKU001', 'Laptop', 'Electronics', 55000),
    ('SKU002', 'Keyboard', 'Electronics', 1500),
    ('SKU003', 'Mouse', 'Electronics', 700),
    ('SKU004', 'Monitor', 'Electronics', 12000),
    ('SKU005', 'Office Chair', 'Furniture', 6500),
    ('SKU006', 'Study Table', 'Furniture', 8500),
    ('SKU007', 'Notebook', 'Stationery', 80),
    ('SKU008', 'Pen Set', 'Stationery', 120),
    ('SKU009', 'Backpack', 'Accessories', 1800),
    ('SKU010', 'USB Cable', 'Accessories', 350)
ON CONFLICT (sku) DO NOTHING;

-- Initial inventory
INSERT INTO inventory_service.inventory
    (sku, quantity, reorder_level)
VALUES
    ('SKU001', 50, 10),
    ('SKU002', 120, 20),
    ('SKU003', 150, 30),
    ('SKU004', 8, 10),
    ('SKU005', 25, 5),
    ('SKU006', 15, 5),
    ('SKU007', 300, 50),
    ('SKU008', 200, 40),
    ('SKU009', 7, 10),
    ('SKU010', 250, 30)
ON CONFLICT (sku) DO NOTHING;
