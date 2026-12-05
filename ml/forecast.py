import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from forecast_engine import recursive_forecast

ROOT = Path(__file__).resolve().parent

DATA = ROOT / "data"
MODELS = ROOT / "models"
RESULTS = ROOT / "results"

bundle = joblib.load(
    MODELS / "best_model.joblib"
)

history = pd.read_csv(
    DATA / "daily_demand.csv",
    parse_dates=["date"]
)

print("=" * 60)
print("STOCKFLOW AI - SEVEN DAY FORECASTING")
print("=" * 60)

print("Selected model:", bundle["model_name"])

# Seven-day holdout backtesting

last_date = history["date"].max()

cutoff = last_date - pd.Timedelta(days=7)

backtest_history = history[
    history["date"] <= cutoff
].copy()

actual = history[
    history["date"] > cutoff
][["sku", "date", "demand"]]

backtest = recursive_forecast(
    backtest_history,
    bundle,
    horizon=7
)

comparison = backtest.merge(
    actual,
    on=["sku", "date"],
    validate="one_to_one"
)

if len(comparison) != len(actual):
    raise ValueError("Backtest records do not match")

comparison["absolute_error"] = np.abs(
    comparison["demand"] -
    comparison["predicted_demand"]
)

error = (
    comparison["demand"] -
    comparison["predicted_demand"]
)

sku_totals = comparison.groupby("sku")[
    ["demand", "predicted_demand"]
].sum()

metrics = {
    "model": bundle["model_name"],
    "forecast_horizon": 7,
    "backtest_start": str(
        comparison["date"].min().date()
    ),
    "backtest_end": str(
        comparison["date"].max().date()
    ),
    "records": len(comparison),
    "daily_MAE": float(np.abs(error).mean()),
    "daily_RMSE": float(
        np.sqrt(np.mean(error ** 2))
    ),
    "weekly_SKU_MAE": float(
        np.abs(
            sku_totals["demand"] -
            sku_totals["predicted_demand"]
        ).mean()
    ),
    "total_actual_units": float(
        comparison["demand"].sum()
    ),
    "total_predicted_units": float(
        comparison["predicted_demand"].sum()
    )
}

comparison.to_csv(
    RESULTS / "seven_day_backtest.csv",
    index=False
)

with open(
    RESULTS / "seven_day_metrics.json", "w"
) as file:

    json.dump(metrics, file, indent=4)

print("\nSEVEN-DAY BACKTEST RESULTS")
print(json.dumps(metrics, indent=4))

# Future forecast using all observed history

forecast = recursive_forecast(
    history,
    bundle,
    horizon=7
)

forecast.to_csv(
    RESULTS / "future_forecast.csv",
    index=False
)

print("\nFUTURE FORECAST")
print("Forecast start:", forecast["date"].min())
print("Forecast end:", forecast["date"].max())
print("Products:", forecast["sku"].nunique())
print("Prediction records:", len(forecast))
print(
    "Expected total units:",
    round(forecast["predicted_demand"].sum(), 2)
)

print("\nDAILY FORECAST SUMMARY")

print(
    forecast.groupby("date")[
        "predicted_demand"
    ].sum().round(2)
)

print("\nForecasting completed successfully.")
