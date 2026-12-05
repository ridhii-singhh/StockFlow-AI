import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent

DATA = ROOT / "data"
RESULTS = ROOT / "results"

LEAD_TIME = 3
HORIZON = 7
Z_SCORE = 1.645

print("=" * 60)
print("STOCKFLOW AI - INTELLIGENT RESTOCKING")
print("=" * 60)

products = pd.read_csv(DATA / "products.csv")
inventory = pd.read_csv(DATA / "inventory.csv")

history = pd.read_csv(
    DATA / "daily_demand.csv",
    parse_dates=["date"]
)

forecast = pd.read_csv(
    RESULTS / "future_forecast.csv",
    parse_dates=["date"]
)

# Seven-day expected demand

weekly = (
    forecast.groupby("sku")["predicted_demand"]
    .sum()
    .reset_index(name="predicted_7day_demand")
)

# Expected demand during supplier lead time

lead_demand = (
    forecast[forecast["forecast_day"] <= LEAD_TIME]
    .groupby("sku")["predicted_demand"]
    .sum()
    .reset_index(name="lead_time_demand")
)

# Historical demand variability

recent = (
    history.sort_values(["sku", "date"])
    .groupby("sku")
    .tail(30)
)

variability = (
    recent.groupby("sku")["demand"]
    .agg(
        historical_daily_mean="mean",
        historical_daily_std="std"
    )
    .reset_index()
)

df = products.merge(
    inventory,
    on="sku",
    validate="one_to_one"
)

df = df.merge(weekly, on="sku")
df = df.merge(lead_demand, on="sku")
df = df.merge(variability, on="sku")

df = df.rename(
    columns={"quantity": "current_stock"}
)

# Daily forecast

df["predicted_daily_demand"] = (
    df["predicted_7day_demand"] / HORIZON
)

# Safety stock

df["safety_stock"] = np.ceil(
    Z_SCORE *
    df["historical_daily_std"].fillna(0) *
    np.sqrt(LEAD_TIME)
).astype(int)

# Dynamic reorder point

df["dynamic_reorder_point"] = np.ceil(
    df["lead_time_demand"] +
    df["safety_stock"]
).astype(int)

# Recommended target inventory

df["target_stock"] = np.ceil(
    np.maximum.reduce([
        (
            df["predicted_7day_demand"] +
            df["safety_stock"]
        ).to_numpy(),
        df["dynamic_reorder_point"].to_numpy(),
        df["reorder_level"].to_numpy()
    ])
).astype(int)

# Recommended purchase quantity

df["recommended_restock"] = (
    df["target_stock"] -
    df["current_stock"]
).clip(lower=0).astype(int)

# Estimated days of stock remaining

df["days_of_stock_remaining"] = np.divide(
    df["current_stock"].to_numpy(dtype=float),
    df["predicted_daily_demand"].to_numpy(dtype=float),
    out=np.full(len(df), np.nan),
    where=(
        df["predicted_daily_demand"].to_numpy() > 0
    )
)

# Rule-based inventory risk

conditions = [

    df["current_stock"] == 0,

    df["current_stock"] < df["lead_time_demand"],

    df["current_stock"] < df["target_stock"]
]

df["risk_level"] = np.select(
    conditions,
    ["CRITICAL", "HIGH", "MEDIUM"],
    default="LOW"
)

priority_map = {
    "CRITICAL": 1,
    "HIGH": 2,
    "MEDIUM": 3,
    "LOW": 4
}

df["priority"] = df["risk_level"].map(
    priority_map
)

# Retail-value proxy, not actual procurement cost

df["restock_retail_value"] = (
    df["recommended_restock"] *
    df["price"]
)

df["recommendation"] = np.select(

    [
        df["risk_level"] == "CRITICAL",
        df["risk_level"] == "HIGH",
        df["risk_level"] == "MEDIUM"
    ],

    [
        "Immediate stock replenishment",
        "Urgent purchase order",
        "Schedule replenishment"
    ],

    default="Stock sufficient"
)

df = df.sort_values(
    ["priority", "recommended_restock"],
    ascending=[True, False]
)

df = df.round(4)

df.to_csv(
    RESULTS / "restock_recommendations.csv",
    index=False
)

summary = {

    "total_products": len(df),

    "critical_risk": int(
        (df["risk_level"] == "CRITICAL").sum()
    ),

    "high_risk": int(
        (df["risk_level"] == "HIGH").sum()
    ),

    "medium_risk": int(
        (df["risk_level"] == "MEDIUM").sum()
    ),

    "low_risk": int(
        (df["risk_level"] == "LOW").sum()
    ),

    "products_requiring_restock": int(
        (df["recommended_restock"] > 0).sum()
    ),

    "total_restock_units": int(
        df["recommended_restock"].sum()
    ),

    "predicted_weekly_demand": float(
        df["predicted_7day_demand"].sum()
    ),

    "restock_retail_value": float(
        df["restock_retail_value"].sum()
    ),

    "lead_time_days": LEAD_TIME,

    "forecast_start": str(
        forecast["date"].min().date()
    ),

    "forecast_end": str(
        forecast["date"].max().date()
    ),

    "risk_method": "Rule-based classification"
}

with open(
    RESULTS / "restock_summary.json", "w"
) as file:

    json.dump(summary, file, indent=4)

print("\nINVENTORY INTELLIGENCE SUMMARY")
print(json.dumps(summary, indent=4))

print("\nTOP 15 RESTOCK PRIORITIES")

print(
    df[
        [
            "sku",
            "name",
            "current_stock",
            "predicted_7day_demand",
            "safety_stock",
            "recommended_restock",
            "risk_level"
        ]
    ].head(15).to_string(index=False)
)

print("\nRestocking recommendations generated.")
