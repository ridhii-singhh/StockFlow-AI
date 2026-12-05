import csv
import json
import math
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from prometheus_fastapi_instrumentator import Instrumentator

ROOT = Path(__file__).resolve().parent
ARTIFACTS = ROOT / "artifacts"

app = FastAPI(
    title="StockFlow AI - ML Service",
    description="Demand forecasting and intelligent restocking",
    version="1.0.0"
)


def read_json(filename):
    with open(
        ARTIFACTS / filename,
        encoding="utf-8"
    ) as file:
        return json.load(file)


def read_csv(filename):
    with open(
        ARTIFACTS / filename,
        encoding="utf-8"
    ) as file:
        return list(csv.DictReader(file))


def numeric(value):

    if value == "":
        return None

    try:
        number = float(value)

        if not math.isfinite(number):
            return None

        return int(number) if number.is_integer() else number

    except (ValueError, TypeError):
        return value


def normalize(row):

    return {
        key: value if key in [
            "sku",
            "name",
            "category",
            "date",
            "updated_at",
            "risk_level",
            "recommendation",
            "Model",
            "Split"
        ] else numeric(value)

        for key, value in row.items()
    }


METADATA = read_json("model_metadata.json")
SUMMARY = read_json("restock_summary.json")
BACKTEST = read_json("seven_day_metrics.json")

COMPARISON = [
    normalize(row)
    for row in read_csv("model_comparison.csv")
]

FORECASTS = [
    normalize(row)
    for row in read_csv("future_forecast.csv")
]

RECOMMENDATIONS = [
    normalize(row)
    for row in read_csv("restock_recommendations.csv")
]

Instrumentator().instrument(app).expose(app)


@app.get("/")
def home():

    return {
        "service": "StockFlow ML Service",
        "version": "1.0.0",
        "model": METADATA["selected_model"],
        "inference_mode": "batch",
        "status": "running"
    }


@app.get("/health")
def health():

    return {
        "status": "healthy",
        "artifacts": "loaded",
        "model": METADATA["selected_model"],
        "forecast_records": len(FORECASTS),
        "recommendation_records": len(RECOMMENDATIONS)
    }


@app.get("/ml/summary")
def summary():

    return {
        **SUMMARY,
        "selected_model": METADATA["selected_model"],
        "history_end": METADATA["history_end"],
        "inference_mode": "batch",
        "inventory_source": "extracted snapshot"
    }


@app.get("/ml/model")
def model_information():

    return METADATA


@app.get("/ml/model-comparison")
def model_comparison():

    return {
        "models": COMPARISON
    }


@app.get("/ml/backtest")
def backtest():

    return BACKTEST


@app.get("/ml/forecast")
def forecasts(
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0)
):

    return {
        "total": len(FORECASTS),
        "limit": limit,
        "offset": offset,
        "forecasts": FORECASTS[offset:offset + limit]
    }


@app.get("/ml/forecast/daily")
def daily_forecast():

    totals = {}

    for row in FORECASTS:

        date = row["date"]

        totals[date] = (
            totals.get(date, 0)
            + row["predicted_demand"]
        )

    return {
        "forecast": [
            {
                "date": date,
                "predicted_demand": round(value, 4)
            }
            for date, value in sorted(totals.items())
        ]
    }


@app.get("/ml/forecast/{sku}")
def product_forecast(sku: str):

    sku = sku.upper()

    rows = [
        row for row in FORECASTS
        if row["sku"] == sku
    ]

    if not rows:
        raise HTTPException(
            status_code=404,
            detail="Product forecast not found"
        )

    return {
        "sku": sku,
        "model": METADATA["selected_model"],
        "forecast_horizon": len(rows),
        "predicted_total_demand": round(
            sum(
                row["predicted_demand"]
                for row in rows
            ), 4
        ),
        "forecast": rows
    }


@app.get("/ml/recommendations")
def recommendations(
    risk: str = "ALL",
    search: str = "",
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0)
):

    risk = risk.upper()

    allowed = [
        "ALL",
        "CRITICAL",
        "HIGH",
        "MEDIUM",
        "LOW"
    ]

    if risk not in allowed:
        raise HTTPException(
            status_code=400,
            detail="Invalid inventory risk level"
        )

    rows = RECOMMENDATIONS

    if risk != "ALL":

        rows = [
            row for row in rows
            if row["risk_level"] == risk
        ]

    if search:

        query = search.lower()

        rows = [
            row for row in rows
            if query in row["sku"].lower()
            or query in row["name"].lower()
        ]

    return {
        "total": len(rows),
        "limit": limit,
        "offset": offset,
        "recommendations": rows[offset:offset + limit]
    }


@app.get("/ml/recommendations/{sku}")
def product_recommendation(sku: str):

    sku = sku.upper()

    for row in RECOMMENDATIONS:

        if row["sku"] == sku:
            return row

    raise HTTPException(
        status_code=404,
        detail="Product recommendation not found"
    )
