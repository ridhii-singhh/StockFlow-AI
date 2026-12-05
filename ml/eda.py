from pathlib import Path

import pandas as pd
import numpy as np
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import seaborn as sns

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
RESULTS = ROOT / "results"

RESULTS.mkdir(exist_ok=True)

sns.set_theme(style="whitegrid")

products = pd.read_csv(DATA / "products.csv")
inventory = pd.read_csv(DATA / "inventory.csv")
orders = pd.read_csv(DATA / "orders.csv")

orders["created_at"] = pd.to_datetime(
    orders["created_at"], utc=True
)

print("=" * 60)
print("STOCKFLOW AI - EXPLORATORY DATA ANALYSIS")
print("=" * 60)

for name, df in {
    "Products": products,
    "Inventory": inventory,
    "Orders": orders
}.items():

    print(f"\n{name}")
    print("Shape:", df.shape)
    print("Missing values:", df.isnull().sum().sum())
    print("Duplicate rows:", df.duplicated().sum())

print("\nORDER STATUS DISTRIBUTION")
print(orders["status"].value_counts())

print("\nDATE RANGE")
print("Start:", orders["created_at"].min())
print("End:", orders["created_at"].max())

print("\nDUPLICATE ORDER IDS")
print(orders["order_id"].duplicated().sum())

print("\nINVALID QUANTITIES")
print((orders["quantity"] <= 0).sum())

print("\nUNKNOWN PRODUCT SKUS")
print((~orders["sku"].isin(products["sku"])).sum())

confirmed = orders[
    orders["status"] == "CONFIRMED"
].copy()

confirmed["date"] = confirmed["created_at"].dt.date

print("\nCONFIRMED SALES SUMMARY")
print("Confirmed orders:", len(confirmed))
print("Total units sold:", confirmed["quantity"].sum())
print("Unique products sold:", confirmed["sku"].nunique())

print("\nQUANTITY STATISTICS")
print(confirmed["quantity"].describe())

# IQR-based outlier analysis

q1 = confirmed["quantity"].quantile(0.25)
q3 = confirmed["quantity"].quantile(0.75)
iqr = q3 - q1

lower = q1 - 1.5 * iqr
upper = q3 + 1.5 * iqr

outliers = confirmed[
    (confirmed["quantity"] < lower) |
    (confirmed["quantity"] > upper)
]

print("\nOUTLIER ANALYSIS")
print("Lower bound:", lower)
print("Upper bound:", upper)
print("Potential outliers:", len(outliers))

# Graph 1: Order status distribution

plt.figure(figsize=(8, 5))
sns.countplot(data=orders, x="status")
plt.title("Order Status Distribution")
plt.tight_layout()
plt.savefig(RESULTS / "order_status.png", dpi=160)
plt.close()

# Graph 2: Quantity distribution

plt.figure(figsize=(9, 5))
sns.histplot(confirmed["quantity"], discrete=True)
plt.title("Quantity per Confirmed Order")
plt.tight_layout()
plt.savefig(RESULTS / "quantity_distribution.png", dpi=160)
plt.close()

# Graph 3: Quantity boxplot

plt.figure(figsize=(8, 4))
sns.boxplot(x=confirmed["quantity"])
plt.title("Order Quantity Outlier Analysis")
plt.tight_layout()
plt.savefig(RESULTS / "quantity_boxplot.png", dpi=160)
plt.close()

# Graph 4: Daily demand

daily = confirmed.groupby("date")["quantity"].sum()

plt.figure(figsize=(14, 5))
plt.plot(pd.to_datetime(daily.index), daily.values)
plt.title("Historical Daily Demand")
plt.xlabel("Date")
plt.ylabel("Units Sold")
plt.tight_layout()
plt.savefig(RESULTS / "daily_demand.png", dpi=160)
plt.close()

# Graph 5: Monthly demand

confirmed["month"] = (
    confirmed["created_at"].dt.strftime("%Y-%m")
)

monthly = confirmed.groupby("month")["quantity"].sum()

plt.figure(figsize=(12, 5))
monthly.plot(kind="bar")
plt.title("Monthly Product Demand")
plt.ylabel("Units Sold")
plt.xticks(rotation=45)
plt.tight_layout()
plt.savefig(RESULTS / "monthly_demand.png", dpi=160)
plt.close()

# Graph 6: Category-wise demand

merged = confirmed.merge(
    products[["sku", "category"]],
    on="sku",
    how="left"
)

category = merged.groupby("category")["quantity"].sum()
category = category.sort_values()

plt.figure(figsize=(10, 6))
category.plot(kind="barh")
plt.title("Category-wise Demand")
plt.xlabel("Units Sold")
plt.tight_layout()
plt.savefig(RESULTS / "category_demand.png", dpi=160)
plt.close()

# Graph 7: Top 15 products

top_products = (
    confirmed.groupby("sku")["quantity"]
    .sum()
    .nlargest(15)
    .sort_values()
)

plt.figure(figsize=(10, 7))
top_products.plot(kind="barh")
plt.title("Top 15 Products by Historical Demand")
plt.xlabel("Units Sold")
plt.tight_layout()
plt.savefig(RESULTS / "top_products.png", dpi=160)
plt.close()

print("\nAll seven EDA visualizations saved.")
print("EDA completed successfully.")
