from pathlib import Path

import pandas as pd
import numpy as np

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"

print("=" * 60)
print("STOCKFLOW AI - DATA PREPROCESSING")
print("=" * 60)

products = pd.read_csv(DATA / "products.csv")
orders = pd.read_csv(DATA / "orders.csv")

# 1. Data cleaning

initial_count = len(orders)

orders = orders.drop_duplicates()

orders["quantity"] = pd.to_numeric(
    orders["quantity"], errors="coerce"
)

orders["created_at"] = pd.to_datetime(
    orders["created_at"],
    utc=True,
    errors="coerce"
)

orders = orders.dropna(
    subset=["sku", "quantity", "created_at", "status"]
)

orders = orders[orders["quantity"] > 0]

orders = orders[
    orders["sku"].isin(products["sku"])
]

print("Original records:", initial_count)
print("Valid records:", len(orders))

if orders["order_id"].duplicated().any():
    raise ValueError("Conflicting duplicate order IDs found")

# 2. Select historical confirmed transactions

orders = orders[orders["status"] == "CONFIRMED"].copy()

orders["date"] = (
    orders["created_at"]
    .dt.tz_convert(None)
    .dt.normalize()
)

# Use the complete historical seed period.
# Exclude later operational/demo transactions.

start_date = pd.Timestamp("2025-12-01")
end_date = pd.Timestamp("2026-11-30")

orders = orders[
    orders["date"].between(start_date, end_date)
].copy()

print("Historical confirmed orders:", len(orders))

# 3. Aggregate daily demand per SKU

daily = (
    orders.groupby(["sku", "date"])["quantity"]
    .sum()
    .reset_index(name="demand")
)

# 4. Create complete SKU-date grid

dates = pd.date_range(
    start=start_date,
    end=end_date,
    freq="D"
)

grid = pd.MultiIndex.from_product(
    [products["sku"].unique(), dates],
    names=["sku", "date"]
).to_frame(index=False)

df = grid.merge(
    daily,
    on=["sku", "date"],
    how="left"
)

df["demand"] = df["demand"].fillna(0)

df = df.merge(
    products[["sku", "category", "price"]],
    on="sku",
    how="left",
    validate="many_to_one"
)

df = df.sort_values(
    ["sku", "date"]
).reset_index(drop=True)

print("Complete daily dataset:", df.shape)
print("Days per SKU:", len(dates))

print(
    "Zero-demand percentage:",
    round((df["demand"] == 0).mean() * 100, 2)
)

# Save full history for recursive forecasting

df.to_csv(
    DATA / "daily_demand.csv",
    index=False
)

# 5. Calendar features

df["day_of_week"] = df["date"].dt.dayofweek
df["day_of_month"] = df["date"].dt.day
df["month"] = df["date"].dt.month
df["quarter"] = df["date"].dt.quarter

df["is_weekend"] = (
    df["day_of_week"] >= 5
).astype(int)

# 6. Lag features

for lag in [1, 3, 7, 14, 30]:

    df[f"lag_{lag}"] = (
        df.groupby("sku")["demand"]
        .shift(lag)
    )

# 7. Rolling statistical features
# Shift by one day to avoid target leakage

for window in [7, 14, 30]:

    df[f"rolling_mean_{window}"] = (
        df.groupby("sku")["demand"]
        .transform(
            lambda x: x.shift(1)
            .rolling(window).mean()
        )
    )

    df[f"rolling_std_{window}"] = (
        df.groupby("sku")["demand"]
        .transform(
            lambda x: x.shift(1)
            .rolling(window).std()
        )
    )

# 8. Remove initial rows lacking historical context

before = len(df)

df = df.dropna().reset_index(drop=True)

print("\nFEATURE ENGINEERING")
print("Rows before:", before)
print("Rows after:", len(df))
print("Total columns:", len(df.columns))
print("Remaining missing values:", df.isnull().sum().sum())

# 9. Save model-ready dataset

df.to_csv(
    DATA / "forecast_dataset.csv",
    index=False
)

print("\nDATASET PREVIEW")
print(df.head().to_string())

print("\nFEATURE COLUMNS")
print(df.columns.tolist())

print("\nPreprocessing completed successfully.")
