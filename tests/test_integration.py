import unittest
import urllib.request
import json
import os


PRODUCT_API = os.getenv(
    "PRODUCT_API", "http://127.0.0.1:8001"
)
INVENTORY_API = os.getenv(
    "INVENTORY_API", "http://127.0.0.1:8002"
)
ORDER_API = os.getenv(
    "ORDER_API", "http://127.0.0.1:8003"
)
FRONTEND = os.getenv(
    "FRONTEND", "http://127.0.0.1:8501"
)


def get_json(url):
    with urllib.request.urlopen(url, timeout=30) as response:
        return json.loads(response.read())


class TestStockFlow(unittest.TestCase):

    def test_product_health(self):
        data = get_json(PRODUCT_API + "/health")
        self.assertEqual(data["status"], "healthy")
        self.assertEqual(data["database"], "connected")

    def test_inventory_health(self):
        data = get_json(INVENTORY_API + "/health")
        self.assertEqual(data["status"], "healthy")
        self.assertEqual(data["database"], "connected")

    def test_order_health(self):
        data = get_json(ORDER_API + "/health")
        self.assertEqual(data["status"], "healthy")
        self.assertEqual(data["database"], "connected")

    def test_product_listing(self):
        data = get_json(PRODUCT_API + "/products?limit=10")
        self.assertEqual(len(data["products"]), 10)
        self.assertGreaterEqual(data["total"], 1000)

    def test_single_product(self):
        data = get_json(PRODUCT_API + "/products/SKU001")
        self.assertIsNotNone(data)

    def test_categories(self):
        data = get_json(PRODUCT_API + "/categories")
        self.assertTrue(data)

    def test_inventory_listing(self):
        data = get_json(INVENTORY_API + "/inventory?limit=10")
        self.assertEqual(len(data["inventory"]), 10)

    def test_inventory_summary(self):
        data = get_json(INVENTORY_API + "/inventory/summary")
        self.assertGreaterEqual(
            data["summary"]["total_skus"], 1000
        )

    def test_order_listing(self):
        data = get_json(ORDER_API + "/orders?limit=10")
        self.assertEqual(len(data["orders"]), 10)

    def test_frontend_health(self):
        with urllib.request.urlopen(
            FRONTEND + "/_stcore/health", timeout=30
        ) as response:
            self.assertEqual(response.status, 200)


if __name__ == "__main__":
    unittest.main(verbosity=2)
