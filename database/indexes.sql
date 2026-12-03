CREATE INDEX IF NOT EXISTS idx_products_category
ON product_service.products(category);

CREATE INDEX IF NOT EXISTS idx_orders_sku
ON order_service.orders(sku);

CREATE INDEX IF NOT EXISTS idx_orders_created_at
ON order_service.orders(created_at DESC);

CREATE INDEX IF NOT EXISTS idx_orders_status_date
ON order_service.orders(status, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_inventory_quantity
ON inventory_service.inventory(quantity);

ANALYZE product_service.products;
ANALYZE inventory_service.inventory;
ANALYZE order_service.orders;