import json
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt

from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OrdinalEncoder
from sklearn.pipeline import Pipeline

from sklearn.ensemble import (
    RandomForestRegressor,
    HistGradientBoostingRegressor
)

from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    r2_score
)

ROOT = Path(__file__).resolve().parent

DATA = ROOT / "data"
MODELS = ROOT / "models"
RESULTS = ROOT / "results"

MODELS.mkdir(exist_ok=True)
RESULTS.mkdir(exist_ok=True)

RANDOM_STATE = 42

print("=" * 65)
print("STOCKFLOW AI - DEMAND FORECASTING MODEL TRAINING")
print("=" * 65)

# 1. Load preprocessed dataset

df = pd.read_csv(
    DATA / "forecast_dataset.csv",
    parse_dates=["date"]
)

df = df.sort_values(
    ["date", "sku"]
).reset_index(drop=True)

if df.isnull().any().any():
    raise ValueError("Dataset contains missing values")

print("\nDataset shape:", df.shape)

# 2. Define input features and target

TARGET = "demand"

FEATURES = [
    "category",
    "price",
    "day_of_week",
    "day_of_month",
    "month",
    "quarter",
    "is_weekend",
    "lag_1",
    "lag_3",
    "lag_7",
    "lag_14",
    "lag_30",
    "rolling_mean_7",
    "rolling_mean_14",
    "rolling_mean_30",
    "rolling_std_7",
    "rolling_std_14",
    "rolling_std_30"
]

CATEGORICAL = ["category"]

NUMERICAL = [
    col for col in FEATURES
    if col not in CATEGORICAL
]

print("Number of input features:", len(FEATURES))

# 3. Chronological train-validation-test split

dates = sorted(df["date"].unique())

train_end = dates[int(len(dates) * 0.70)]
val_end = dates[int(len(dates) * 0.85)]

train = df[df["date"] < train_end].copy()

validation = df[
    (df["date"] >= train_end) &
    (df["date"] < val_end)
].copy()

test = df[df["date"] >= val_end].copy()

X_train = train[FEATURES]
y_train = train[TARGET]

X_val = validation[FEATURES]
y_val = validation[TARGET]

X_test = test[FEATURES]
y_test = test[TARGET]

print("\nCHRONOLOGICAL SPLIT")

for name, data in {
    "Training": train,
    "Validation": validation,
    "Testing": test
}.items():

    print(f"\n{name}")
    print("Records:", len(data))
    print("Start:", data["date"].min())
    print("End:", data["date"].max())

# 4. Evaluation function

def evaluate(actual, predicted):

    predicted = np.maximum(
        np.asarray(predicted), 0
    )

    actual = np.asarray(actual)

    denominator = np.abs(actual).sum()

    wape = (
        np.abs(actual - predicted).sum()
        / denominator * 100
        if denominator > 0 else None
    )

    return {
        "MAE": float(
            mean_absolute_error(actual, predicted)
        ),
        "RMSE": float(
            np.sqrt(
                mean_squared_error(actual, predicted)
            )
        ),
        "R2": float(
            r2_score(actual, predicted)
        ),
        "WAPE": (
            float(wape) if wape is not None else None
        ),
        "Actual_Units": float(actual.sum()),
        "Predicted_Units": float(predicted.sum())
    }

# 5. Feature preprocessing

def make_preprocessor():

    return ColumnTransformer(
        transformers=[
            (
                "category",
                OrdinalEncoder(
                    handle_unknown="use_encoded_value",
                    unknown_value=-1
                ),
                CATEGORICAL
            ),
            (
                "numeric",
                "passthrough",
                NUMERICAL
            )
        ]
    )

# 6. Define models

models = {

    "Random Forest": Pipeline([
        ("preprocessor", make_preprocessor()),

        ("regressor", RandomForestRegressor(
            n_estimators=40,
            max_depth=12,
            min_samples_leaf=15,
            max_samples=0.6,
            n_jobs=2,
            random_state=RANDOM_STATE
        ))
    ]),

    "Histogram Gradient Boosting": Pipeline([
        ("preprocessor", make_preprocessor()),

        ("regressor", HistGradientBoostingRegressor(
            max_iter=100,
            learning_rate=0.08,
            max_leaf_nodes=31,
            min_samples_leaf=30,
            l2_regularization=1.0,
            early_stopping=False,
            random_state=RANDOM_STATE
        ))
    ])
}

# 7. Train and evaluate on validation data

results = []

trained_models = {}

validation_predictions = {

    "Zero Demand Baseline": np.zeros(
        len(validation)
    ),

    "Moving Average": validation[
        "rolling_mean_30"
    ].values
}

for name, predictions in validation_predictions.items():

    metrics = evaluate(y_val, predictions)

    results.append({
        "Model": name,
        "Split": "Validation",
        "Training_Seconds": 0,
        **metrics
    })

    print(f"\n{name}")
    print(metrics)

for name, model in models.items():

    print(f"\nTraining {name}...", flush=True)

    start = time.perf_counter()

    model.fit(X_train, y_train)

    elapsed = time.perf_counter() - start

    predictions = model.predict(X_val)

    metrics = evaluate(y_val, predictions)

    results.append({
        "Model": name,
        "Split": "Validation",
        "Training_Seconds": round(elapsed, 2),
        **metrics
    })

    trained_models[name] = model

    print("Training time:", round(elapsed, 2))
    print("Validation metrics:", metrics)

    filename = (
        name.lower().replace(" ", "_")
        + ".joblib"
    )

    joblib.dump(
        model,
        MODELS / filename,
        compress=3
    )

# 8. Select model using validation RMSE

validation_results = pd.DataFrame(results)

best_row = validation_results.sort_values(
    "RMSE"
).iloc[0]

best_name = str(best_row["Model"])

print("\n" + "=" * 65)
print("SELECTED MODEL:", best_name)
print("Validation RMSE:", best_row["RMSE"])
print("=" * 65)

# 9. Final test evaluation

test_predictions = {

    "Zero Demand Baseline": np.zeros(
        len(test)
    ),

    "Moving Average": test[
        "rolling_mean_30"
    ].values
}

for name, model in trained_models.items():

    test_predictions[name] = model.predict(X_test)

for name, predictions in test_predictions.items():

    metrics = evaluate(y_test, predictions)

    results.append({
        "Model": name,
        "Split": "Test",
        "Training_Seconds": 0,
        **metrics
    })

# 10. Save evaluation results

comparison = pd.DataFrame(results)

comparison.to_csv(
    RESULTS / "model_comparison.csv",
    index=False
)

print("\nCOMPLETE MODEL COMPARISON")

print(
    comparison.round(4).to_string(index=False)
)

# 11. Save selected forecasting model

bundle = {
    "model_name": best_name,
    "model": trained_models.get(best_name),
    "features": FEATURES,
    "target": TARGET,
    "history_end": str(df["date"].max().date()),
    "selection_metric": "Validation RMSE"
}

joblib.dump(
    bundle,
    MODELS / "best_model.joblib",
    compress=3
)

best_test = evaluate(
    y_test,
    test_predictions[best_name]
)

metadata = {
    "selected_model": best_name,
    "validation_rmse": float(best_row["RMSE"]),
    "test_metrics": best_test,
    "training_records": len(train),
    "validation_records": len(validation),
    "testing_records": len(test),
    "features": FEATURES,
    "history_end": str(df["date"].max().date()),
    "evaluation_type": "Rolling one-day-ahead"
}

with open(
    RESULTS / "model_metadata.json", "w"
) as file:

    json.dump(
        metadata, file, indent=4,
        allow_nan=False
    )

# 12. Save individual predictions

prediction_df = test[
    ["sku", "date", "demand"]
].copy()

prediction_df = prediction_df.rename(
    columns={"demand": "actual_demand"}
)

for name, predictions in test_predictions.items():

    column = name.lower().replace(" ", "_")

    prediction_df[column] = np.maximum(
        predictions, 0
    )

prediction_df["selected_model_prediction"] = (
    np.maximum(test_predictions[best_name], 0)
)

prediction_df.to_csv(
    RESULTS / "test_predictions.csv",
    index=False
)

# 13. Visualize model comparison

test_results = comparison[
    comparison["Split"] == "Test"
].copy()

for metric in ["MAE", "RMSE", "R2", "WAPE"]:

    plt.figure(figsize=(10, 5))

    plt.bar(
        test_results["Model"],
        test_results[metric]
    )

    plt.title(f"Forecasting Model Comparison - {metric}")

    plt.ylabel(metric)
    plt.xticks(rotation=15)
    plt.tight_layout()

    plt.savefig(
        RESULTS / f"comparison_{metric.lower()}.png",
        dpi=160
    )

    plt.close()

# 14. Actual vs predicted daily total demand

daily = prediction_df.groupby("date")[
    ["actual_demand", "selected_model_prediction"]
].sum()

plt.figure(figsize=(14, 6))

plt.plot(
    daily.index,
    daily["actual_demand"],
    label="Actual Demand"
)

plt.plot(
    daily.index,
    daily["selected_model_prediction"],
    label="Predicted Demand"
)

plt.title(
    f"Actual vs Predicted Demand - {best_name}"
)

plt.xlabel("Date")
plt.ylabel("Total Daily Units")
plt.legend()
plt.tight_layout()

plt.savefig(
    RESULTS / "actual_vs_predicted.png",
    dpi=160
)

plt.close()

# 15. Feature importance for Random Forest

rf = trained_models["Random Forest"]

importance = pd.Series(
    rf.named_steps["regressor"].feature_importances_,
    index=CATEGORICAL + NUMERICAL
).sort_values()

importance.to_csv(
    RESULTS / "feature_importance.csv"
)

plt.figure(figsize=(10, 8))

importance.plot(kind="barh")

plt.title("Random Forest Feature Importance")
plt.xlabel("Importance")
plt.tight_layout()

plt.savefig(
    RESULTS / "feature_importance.png",
    dpi=160
)

plt.close()

print("\nSELECTED MODEL TEST METRICS")
print(json.dumps(best_test, indent=4))

print("\nModel files saved in:", MODELS)
print("Evaluation results saved in:", RESULTS)

print("\nMODEL TRAINING COMPLETED SUCCESSFULLY")
