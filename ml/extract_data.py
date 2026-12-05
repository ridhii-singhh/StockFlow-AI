import os
from pathlib import Path

import pandas as pd
import psycopg2
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

DATA_DIR = ROOT / "ml" / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

conn = psycopg2.connect(
    host="127.0.0.1",
    port=5433,
    database=os.getenv("POSTGRES_DB"),
    user=os.getenv("POSTGRES_USER"),
    password=os.getenv("POSTGRES_PASSWORD")
)

queries = {
    "products": """
        SELECT sku, name, category, price
        FROM product_service.products
        ORDER BY sku;
    """,

    "inventory": """
        SELECT sku, quantity, reorder_level, updated_at
        FROM inventory_service.inventory
        ORDER BY sku;
    """,

    "orders": """
        SELECT order_id, sku, quantity,
               total_amount, status, created_at
        FROM order_service.orders
        ORDER BY created_at;
    """
}

print("=" * 60)
print("STOCKFLOW AI - DATA EXTRACTION")
print("=" * 60)

try:
    for name, query in queries.items():

        with conn.cursor() as cursor:
            cursor.execute(query)
            rows = cursor.fetchall()
            columns = [col[0] for col in cursor.description]

        df = pd.DataFrame(rows, columns=columns)

        path = DATA_DIR / f"{name}.csv"
        df.to_csv(path, index=False)

        print(f"\nDataset: {name}")
        print(f"Records: {len(df)}")
        print(f"Columns: {len(df.columns)}")
        print(f"Missing values: {df.isnull().sum().sum()}")
        print(f"Saved to: {path}")

finally:
    conn.close()

print("\nData extraction completed successfully.")
