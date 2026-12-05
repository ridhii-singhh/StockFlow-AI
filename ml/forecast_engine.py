import numpy as np
import pandas as pd

LAGS = [1, 3, 7, 14, 30]
WINDOWS = [7, 14, 30]


def recursive_forecast(history, bundle, horizon=7):

    history = history.copy()
    history["date"] = pd.to_datetime(history["date"])

    matrix = history.pivot(
        index="date",
        columns="sku",
        values="demand"
    ).sort_index()

    if len(matrix) < 30:
        raise ValueError("At least 30 days of history required")

    if matrix.isnull().any().any():
        raise ValueError("Incomplete historical SKU-date grid")

    metadata = (
        history[["sku", "category", "price"]]
        .drop_duplicates("sku")
        .set_index("sku")
        .reindex(matrix.columns)
    )

    skus = matrix.columns.to_numpy()
    values = matrix.to_numpy(dtype=float)

    last_date = matrix.index.max()

    predictions = []

    for step in range(1, horizon + 1):

        date = last_date + pd.Timedelta(days=step)

        features = metadata.reset_index().copy()

        features["day_of_week"] = date.dayofweek
        features["day_of_month"] = date.day
        features["month"] = date.month
        features["quarter"] = date.quarter
        features["is_weekend"] = int(date.dayofweek >= 5)

        for lag in LAGS:

            features[f"lag_{lag}"] = values[-lag]

        for window in WINDOWS:

            recent = values[-window:]

            features[f"rolling_mean_{window}"] = (
                recent.mean(axis=0)
            )

            features[f"rolling_std_{window}"] = (
                recent.std(axis=0, ddof=1)
            )

        name = bundle["model_name"]

        if name == "Zero Demand Baseline":

            predicted = np.zeros(len(skus))

        elif name == "Moving Average":

            predicted = features[
                "rolling_mean_30"
            ].to_numpy()

        else:

            predicted = bundle["model"].predict(
                features[bundle["features"]]
            )

        predicted = np.maximum(
            np.asarray(predicted, dtype=float),
            0
        )

        if not np.isfinite(predicted).all():
            raise ValueError("Invalid model predictions")

        predictions.append(pd.DataFrame({
            "sku": skus,
            "date": date,
            "forecast_day": step,
            "predicted_demand": predicted
        }))

        # Append predictions for the next forecast day

        values = np.vstack([
            values,
            predicted.reshape(1, -1)
        ])

    return pd.concat(
        predictions,
        ignore_index=True
    )
