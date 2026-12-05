import os

import pandas as pd
import plotly.express as px
import requests
import streamlit as st

st.set_page_config(
    page_title="StockFlow AI - Demand Forecasting",
    page_icon="AI",
    layout="wide"
)

ML_API = os.getenv(
    "ML_API",
    "http://127.0.0.1:8004"
).rstrip("/")

RISK_COLORS = {
    "CRITICAL": "#ef4444",
    "HIGH": "#f97316",
    "MEDIUM": "#eab308",
    "LOW": "#22c55e"
}


@st.cache_data(ttl=30)
def get_api(endpoint, params=None):

    response = requests.get(
        f"{ML_API}{endpoint}",
        params=params,
        timeout=20
    )

    response.raise_for_status()

    return response.json()


def money(value):
    return f"INR {value / 10000000:.2f} Cr"


st.title("AI Demand Forecasting")
st.caption(
    "Machine learning powered inventory intelligence "
    "and restocking recommendations"
)

if st.sidebar.button("Refresh AI Dashboard"):

    st.cache_data.clear()

    st.rerun()

try:

    summary = get_api("/ml/summary")
    metadata = get_api("/ml/model")
    backtest = get_api("/ml/backtest")

    comparison = pd.DataFrame(
        get_api("/ml/model-comparison")["models"]
    )

    forecast = pd.DataFrame(
        get_api("/ml/forecast/daily")["forecast"]
    )

    recommendations = pd.DataFrame(
        get_api(
            "/ml/recommendations",
            {"limit": 1000}
        )["recommendations"]
    )

except requests.RequestException as error:

    st.error(f"ML Service unavailable: {error}")
    st.stop()


st.info(
    f"Selected model: {summary['selected_model']} | "
    f"Forecast period: {summary['forecast_start']} "
    f"to {summary['forecast_end']} | "
    f"Lead time: {summary['lead_time_days']} days"
)

st.caption(
    "Batch-generated predictions and inventory snapshot. "
    "Refreshing this page does not retrain the model."
)

# ------------------------------------------------
# KEY PERFORMANCE INDICATORS
# ------------------------------------------------

c1, c2, c3, c4 = st.columns(4)

c1.metric(
    "Products Monitored",
    f"{summary['total_products']:,}"
)

c2.metric(
    "Expected Weekly Demand",
    f"{summary['predicted_weekly_demand']:,.0f} units"
)

c3.metric(
    "Products Requiring Restock",
    summary["products_requiring_restock"]
)

c4.metric(
    "Recommended Restock",
    f"{summary['total_restock_units']:,} units"
)

c1, c2, c3, c4 = st.columns(4)

c1.metric("Critical Risk", summary["critical_risk"])
c2.metric("High Risk", summary["high_risk"])
c3.metric("Medium Risk", summary["medium_risk"])
c4.metric("Low Risk", summary["low_risk"])

st.divider()

tabs = st.tabs([
    "Demand Forecast",
    "Restocking Recommendations",
    "Product Intelligence",
    "Model Performance"
])

# ------------------------------------------------
# TAB 1 - DEMAND FORECAST
# ------------------------------------------------

with tabs[0]:

    st.subheader("Seven-Day Demand Forecast")

    forecast["date"] = pd.to_datetime(
        forecast["date"]
    )

    fig = px.line(
        forecast,
        x="date",
        y="predicted_demand",
        markers=True,
        labels={
            "date": "Forecast Date",
            "predicted_demand": "Expected Units"
        }
    )

    fig.update_traces(
        line=dict(width=3, color="#38bdf8")
    )

    st.plotly_chart(fig, use_container_width=True)

    left, right = st.columns(2)

    with left:

        st.subheader("Inventory Risk Distribution")

        risk = pd.DataFrame({
            "Risk": [
                "CRITICAL", "HIGH", "MEDIUM", "LOW"
            ],
            "Products": [
                summary["critical_risk"],
                summary["high_risk"],
                summary["medium_risk"],
                summary["low_risk"]
            ]
        })

        fig = px.pie(
            risk,
            names="Risk",
            values="Products",
            hole=0.55,
            color="Risk",
            color_discrete_map=RISK_COLORS
        )

        st.plotly_chart(
            fig,
            use_container_width=True
        )

    with right:

        st.subheader("Category-wise Forecast")

        categories = (
            recommendations.groupby("category")[
                "predicted_7day_demand"
            ]
            .sum()
            .reset_index()
            .sort_values("predicted_7day_demand")
        )

        fig = px.bar(
            categories,
            x="predicted_7day_demand",
            y="category",
            orientation="h",
            labels={
                "predicted_7day_demand": "Expected Units",
                "category": "Category"
            }
        )

        st.plotly_chart(
            fig,
            use_container_width=True
        )

    st.subheader("Daily Forecast Values")

    st.dataframe(
        forecast,
        use_container_width=True,
        hide_index=True
    )

# ------------------------------------------------
# TAB 2 - RESTOCKING
# ------------------------------------------------

with tabs[1]:

    st.subheader("Intelligent Restocking Recommendations")

    a, b, c = st.columns(3)

    risk_filter = a.selectbox(
        "Risk Level",
        ["ALL", "CRITICAL", "HIGH", "MEDIUM", "LOW"]
    )

    category_filter = b.selectbox(
        "Category",
        ["ALL"] +
        sorted(
            recommendations["category"].unique().tolist()
        )
    )

    search = c.text_input(
        "Search Product or SKU"
    )

    filtered = recommendations.copy()

    if risk_filter != "ALL":

        filtered = filtered[
            filtered["risk_level"] == risk_filter
        ]

    if category_filter != "ALL":

        filtered = filtered[
            filtered["category"] == category_filter
        ]

    if search:

        filtered = filtered[
            filtered["sku"].str.contains(
                search,
                case=False,
                regex=False
            )
            |
            filtered["name"].str.contains(
                search,
                case=False,
                regex=False
            )
        ]

    only_restock = st.checkbox(
        "Show only products requiring restock",
        value=True
    )

    if only_restock:

        filtered = filtered[
            filtered["recommended_restock"] > 0
        ]

    c1, c2, c3 = st.columns(3)

    c1.metric("Matching Products", len(filtered))

    c2.metric(
        "Required Units",
        f"{filtered['recommended_restock'].sum():,.0f}"
    )

    c3.metric(
        "Restock Retail Value",
        money(
            filtered["restock_retail_value"].sum()
        )
    )

    columns = [
        "sku",
        "name",
        "category",
        "current_stock",
        "predicted_7day_demand",
        "safety_stock",
        "dynamic_reorder_point",
        "recommended_restock",
        "risk_level",
        "recommendation"
    ]

    st.dataframe(
        filtered[columns],
        use_container_width=True,
        hide_index=True,
        height=500
    )

    st.download_button(
        "Download Restocking Report",
        data=filtered.to_csv(index=False),
        file_name="stockflow_restock_report.csv",
        mime="text/csv"
    )

    if not filtered.empty:

        top = filtered.nlargest(
            15, "recommended_restock"
        )

        fig = px.bar(
            top,
            x="recommended_restock",
            y="sku",
            orientation="h",
            color="risk_level",
            color_discrete_map=RISK_COLORS,
            hover_data=["name", "current_stock"]
        )

        fig.update_layout(
            yaxis=dict(autorange="reversed")
        )

        st.plotly_chart(
            fig,
            use_container_width=True
        )

    st.caption(
        "Retail value is calculated using selling price, "
        "not actual procurement cost."
    )

# ------------------------------------------------
# TAB 3 - INDIVIDUAL PRODUCT
# ------------------------------------------------

with tabs[2]:

    st.subheader("Product-Level Demand Intelligence")

    labels = {
        row["sku"]: f"{row['sku']} - {row['name']}"
        for _, row in recommendations.iterrows()
    }

    selected_sku = st.selectbox(
        "Select Product",
        sorted(labels.keys()),
        format_func=lambda sku: labels[sku]
    )

    try:

        product = get_api(
            f"/ml/recommendations/{selected_sku}"
        )

        product_forecast = pd.DataFrame(
            get_api(
                f"/ml/forecast/{selected_sku}"
            )["forecast"]
        )

    except requests.RequestException as error:

        st.error(str(error))
        st.stop()

    st.subheader(product["name"])

    a, b, c, d = st.columns(4)

    a.metric(
        "Current Stock",
        product["current_stock"]
    )

    b.metric(
        "Seven-Day Demand",
        f"{product['predicted_7day_demand']:.2f}"
    )

    c.metric(
        "Safety Stock",
        product["safety_stock"]
    )

    d.metric(
        "Recommended Restock",
        product["recommended_restock"]
    )

    a, b, c, d = st.columns(4)

    a.metric(
        "Dynamic Reorder Point",
        product["dynamic_reorder_point"]
    )

    b.metric(
        "Target Stock",
        product["target_stock"]
    )

    days = product["days_of_stock_remaining"]

    c.metric(
        "Estimated Stock Days",
        f"{days:.1f}" if days is not None else "N/A"
    )

    d.metric(
        "Risk Level",
        product["risk_level"]
    )

    if product["risk_level"] in ["CRITICAL", "HIGH"]:

        st.error(product["recommendation"])

    elif product["risk_level"] == "MEDIUM":

        st.warning(product["recommendation"])

    else:

        st.success(product["recommendation"])

    fig = px.bar(
        product_forecast,
        x="date",
        y="predicted_demand",
        title="Product Demand Forecast",
        labels={
            "date": "Date",
            "predicted_demand": "Expected Units"
        }
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

    st.dataframe(
        product_forecast,
        use_container_width=True,
        hide_index=True
    )

# ------------------------------------------------
# TAB 4 - MODEL PERFORMANCE
# ------------------------------------------------

with tabs[3]:

    st.subheader("Machine Learning Model Evaluation")

    metrics = metadata["test_metrics"]

    a, b, c, d = st.columns(4)

    a.metric("Test MAE", f"{metrics['MAE']:.4f}")
    b.metric("Test RMSE", f"{metrics['RMSE']:.4f}")
    c.metric("Test R2", f"{metrics['R2']:.4f}")
    d.metric("Test WAPE", f"{metrics['WAPE']:.2f}%")

    if metrics["R2"] < 0:

        st.warning(
            "SKU-level forecasting performance is limited. "
            "Negative R2 indicates performance below the "
            "evaluation-set mean benchmark."
        )

    st.subheader("Algorithm Comparison")

    split = st.radio(
        "Evaluation Dataset",
        ["Validation", "Test"],
        horizontal=True
    )

    metric = st.selectbox(
        "Evaluation Metric",
        ["RMSE", "MAE", "R2", "WAPE"]
    )

    selected = comparison[
        comparison["Split"] == split
    ]

    fig = px.bar(
        selected,
        x="Model",
        y=metric,
        color="Model",
        title=f"{metric} Comparison - {split}"
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

    st.dataframe(
        comparison,
        use_container_width=True,
        hide_index=True
    )

    st.subheader("Seven-Day Recursive Backtesting")

    actual = backtest["total_actual_units"]
    predicted = backtest["total_predicted_units"]

    error = (
        abs(actual - predicted) / actual * 100
        if actual > 0 else 0
    )

    a, b, c = st.columns(3)

    a.metric(
        "Actual Weekly Demand",
        f"{actual:,.0f}"
    )

    b.metric(
        "Predicted Weekly Demand",
        f"{predicted:,.2f}"
    )

    c.metric(
        "Aggregate Percentage Error",
        f"{error:.2f}%"
    )

    a, b, c = st.columns(3)

    a.metric(
        "Daily MAE",
        f"{backtest['daily_MAE']:.4f}"
    )

    b.metric(
        "Daily RMSE",
        f"{backtest['daily_RMSE']:.4f}"
    )

    c.metric(
        "Weekly SKU MAE",
        f"{backtest['weekly_SKU_MAE']:.4f}"
    )

    fig = px.bar(
        pd.DataFrame({
            "Type": ["Actual", "Predicted"],
            "Units": [actual, predicted]
        }),
        x="Type",
        y="Units",
        color="Type",
        text_auto=".2f"
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

    st.subheader("Model Information")

    st.json(metadata)

    st.caption(
        "Training uses synthetic historical transactions. "
        "Aggregate forecasting error must not be interpreted "
        "as individual product prediction accuracy."
    )

st.divider()

st.caption(
    "StockFlow AI | Demand Forecasting | "
    "Machine Learning | Inventory Intelligence"
)
