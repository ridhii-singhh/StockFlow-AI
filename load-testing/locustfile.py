from locust import HttpUser, task, between


class StockFlowUser(HttpUser):

    wait_time = between(0.05, 0.2)

    @task(5)
    def view_products(self):
        self.client.get(
            "/products?limit=100&offset=0",
            name="/products"
        )

    @task(3)
    def search_products(self):
        self.client.get(
            "/products?search=Laptop",
            name="/products/search"
        )

    @task(2)
    def view_categories(self):
        self.client.get("/categories")

    @task(2)
    def view_single_product(self):
        self.client.get(
            "/products/SKU001",
            name="/products/{sku}"
        )
