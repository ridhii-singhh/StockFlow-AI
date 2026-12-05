import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
RESULTS = ROOT / "results"


def check(condition, message):

    if not condition:
        raise ValueError(message)

    print(f"[PASS] {message}")


products = pd.read_csv(DATA / "products.csv")
history = pd.read_csv(DATA / "daily_demand.csv")
dataset = pd.read_csv(DATA / "forecast_dataset.csv")

forecast = pd.read_csv(RESULTS / "future_forecast.csv")

recommendations = pd.read_csv(
    RESULTS / "restock_recommendations.csv"
)

with open(RESULTS / "model_metadata.json") as file:
    metadata = json.load(file)

with open(RESULTS / "restock_summary.json") as file:
    summary = json.load(file)

check(
    products["sku"].is_unique,
    "Product SKUs are unique"
)

check(
    len(products) > 0,
    "Product dataset is not empty"
)

check(
    not dataset.isnull().any().any(),
    "Training dataset has no missing values"
)

check(
    not history.duplicated(["sku", "date"]).any(),
    "Historical SKU-date combinations are unique"
)

check(
    not forecast.duplicated(["sku", "date"]).any(),
    "Forecast SKU-date combinations are unique"
)

check(
    len(forecast) == len(products) * 7,
    "Seven forecast records per product"
)

check(
    forecast.groupby("sku")["date"].nunique().eq(7).all(),
    "Each SKU has seven distinct forecast dates"
)

check(
    set(forecast["sku"]) == set(products["sku"]),
    "Forecast covers every product"
)

check(
    np.isfinite(forecast["predicted_demand"]).all(),
    "Forecast values are finite"
)

check(
    (forecast["predicted_demand"] >= 0).all(),
    "Forecast values are non-negative"
)

check(
    len(recommendations) == len(products)
    and recommendations["sku"].is_unique
    and set(recommendations["sku"]) == set(products["sku"]),
    "One recommendation per product"
)

check(
    (recommendations["recommended_restock"] >= 0).all(),
    "Restocking quantities are non-negative"
)

check(
    recommendations["risk_level"].isin(
        ["CRITICAL", "HIGH", "MEDIUM", "LOW"]
    ).all(),
    "Inventory risk categories are valid"
)

check(
    sum(summary[key] for key in [
        "critical_risk",
        "high_risk",
        "medium_risk",
        "low_risk"
    ]) == len(products),
    "Risk category counts match product count"
)

metrics = metadata["test_metrics"]

check(
    all(np.isfinite(metrics[key])
        for key in ["MAE", "RMSE", "R2", "WAPE"]),
    "Model evaluation metrics are finite"
)

quality_warnings = []

if metrics["R2"] < 0:
    quality_warnings.append(
        "Negative R2: weak SKU-level prediction performance"
    )

if metrics["WAPE"] > 100:
    quality_warnings.append(
        "WAPE above 100 percent: high relative forecast error"
    )

report = {
    "technical_validation": "PASSED",
    "model": metadata["selected_model"],
    "test_metrics": metrics,
    "quality_warnings": quality_warnings,
    "deployment_scope": "Academic proof of concept"
}

with open(
    RESULTS / "validation_report.json", "w"
) as file:

    json.dump(report, file, indent=4)

for warning in quality_warnings:
    print("[WARNING]", warning)

print("\nTECHNICAL VALIDATION PASSED")
print("Model quality warnings:", len(quality_warnings))
