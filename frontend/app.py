
import os
import math

import pandas as pd
import plotly.express as px
import requests
import streamlit as st

from dotenv import load_dotenv

load_dotenv()

# ==========================================
# PAGE CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="StockFlow AI",
    page_icon="📦",
    layout="wide",
    initial_sidebar_state="expanded"
)

PRODUCT_API = os.getenv(
    "PRODUCT_API",
    "http://127.0.0.1:8001"
)

INVENTORY_API = os.getenv(
    "INVENTORY_API",
    "http://127.0.0.1:8002"
)

ORDER_API = os.getenv(
    "ORDER_API",
    "http://127.0.0.1:8003"
)

# ==========================================
# CUSTOM STYLING
# ==========================================

st.markdown("""
<style>

.block-container {
    padding-top: 2rem;
    padding-bottom: 2rem;
}

[data-testid="stMetric"] {
    background-color: #1E293B;
    padding: 20px;
    border: 1px solid #334155;
    border-radius: 12px;
}

[data-testid="stSidebar"] {
    background-color: #111827;
}

div.stButton > button {
    border-radius: 8px;
}

h1, h2, h3 {
    letter-spacing: -0.5px;
}

</style>
""", unsafe_allow_html=True)


# ==========================================
# API HELPER FUNCTIONS
# ==========================================

def api_request(
    method,
    base_url,
    endpoint,
    params=None,
    payload=None
):

    try:

        response = requests.request(
            method=method,
            url=f"{base_url}{endpoint}",
            params=params,
            json=payload,
            timeout=10
        )

        if response.ok:

            if response.content:
                return response.json()

            return {}

        try:
            detail = response.json().get(
                "detail", response.text
            )
        except ValueError:
            detail = response.text

        st.error(
            f"API Error {response.status_code}: "
            f"{detail}"
        )

    except requests.RequestException:

        st.error(
            f"Unable to connect to {base_url}. "
            "Please check whether the service is running."
        )

    return None


def money(value):

    return f"₹{float(value or 0):,.2f}"


def compact_money(value):

    value = float(value or 0)

    if value >= 10000000:
        return f"₹{value / 10000000:.2f} Cr"

    if value >= 100000:
        return f"₹{value / 100000:.2f} L"

    return f"₹{value:,.0f}"


def table(data):

    if data:

        st.dataframe(
            pd.DataFrame(data),
            use_container_width=True,
            hide_index=True
        )

    else:
        st.info("No matching records found.")


def category_options():

    result = api_request(
        "GET", PRODUCT_API, "/categories"
    )

    if not result:
        return ["All"]

    return ["All"] + [
        row["category"] for row in result
    ]


def service_health(base_url):

    try:

        response = requests.get(
            f"{base_url}/health",
            timeout=3
        )

        if response.ok:

            data = response.json()

            return data.get("status") == "healthy"

    except requests.RequestException:
        pass

    return False


def show_success(message):

    st.session_state["success_message"] = message
    st.rerun()


def page_offset(total, page_size, key):

    max_pages = max(
        1, math.ceil(total / page_size)
    )

    page = st.number_input(
        f"Page (1–{max_pages})",
        min_value=1,
        max_value=max_pages,
        value=1,
        step=1,
        key=key
    )

    return (page - 1) * page_size


# ==========================================
# SIDEBAR NAVIGATION
# ==========================================

with st.sidebar:

    st.title("📦 StockFlow AI")

    st.caption(
        "Enterprise Inventory Intelligence"
    )

    st.divider()

    page = st.radio(
        "WORKSPACE",
        [
            "Overview",
            "Product Management",
            "Inventory Management",
            "Order Management",
            "Business Analytics",
            "System Health"
        ]
    )

    st.divider()

    st.caption("MICROSERVICE ARCHITECTURE")

    st.markdown("""
    - Product Management
    - Inventory Operations
    - Order Processing
    - PostgreSQL Database
    """)

    if st.button(
        "Refresh Dashboard",
        use_container_width=True
    ):
        st.rerun()

    st.divider()

    st.caption(
        "Digital Transformation-I | Group 6"
    )


# Display feedback after successful mutation

if "success_message" in st.session_state:

    st.success(
        st.session_state.pop("success_message")
    )


# ==========================================
# PAGE 1: OVERVIEW
# ==========================================

if page == "Overview":

    st.title("Executive Overview")

    st.caption(
        "Real-time inventory and sales intelligence"
    )

    products = api_request(
        "GET",
        PRODUCT_API,
        "/products",
        params={"limit": 1}
    )

    inventory = api_request(
        "GET",
        INVENTORY_API,
        "/inventory/summary"
    )

    orders = api_request(
        "GET",
        ORDER_API,
        "/orders/summary"
    )

    if (
        products is None
        or inventory is None
        or orders is None
    ):
        st.stop()

    inv = inventory["summary"]

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Total Products",
        f"{products['total']:,}"
    )

    col2.metric(
        "Inventory Units",
        f"{inv['total_units']:,}"
    )

    col3.metric(
        "Total Orders",
        f"{orders['total_orders']:,}"
    )

    col4.metric(
        "Sales Revenue",
        compact_money(orders["total_revenue"])
    )

    st.write("")

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Inventory Retail Value",
        compact_money(inv["inventory_value"])
    )

    col2.metric(
        "Low Stock SKUs",
        inv["low_stock"]
    )

    col3.metric(
        "Out of Stock SKUs",
        inv["out_of_stock"]
    )

    col4.metric(
        "Confirmed Orders",
        f"{orders['confirmed_orders']:,}"
    )

    st.divider()

    left, right = st.columns([2, 1])

    with left:

        st.subheader("Monthly Sales Performance")

        sales = api_request(
            "GET",
            ORDER_API,
            "/orders/monthly-sales"
        )

        if sales:

            df = pd.DataFrame(sales)

            df["revenue"] = pd.to_numeric(
                df["revenue"]
            )

            fig = px.line(
                df,
                x="month",
                y="revenue",
                markers=True,
                template="plotly_dark"
            )

            fig.update_traces(
                line_color="#38BDF8",
                line_width=3
            )

            fig.update_layout(
                xaxis_title="Month",
                yaxis_title="Revenue (INR)",
                height=370
            )

            st.plotly_chart(
                fig,
                use_container_width=True
            )

    with right:

        st.subheader("Inventory Health")

        health_df = pd.DataFrame({
            "Status": [
                "Healthy Stock",
                "Low Stock",
                "Out of Stock"
            ],
            "Products": [
                inv["healthy_stock"],
                inv["low_stock"],
                inv["out_of_stock"]
            ]
        })

        fig = px.pie(
            health_df,
            names="Status",
            values="Products",
            hole=0.65,
            template="plotly_dark",
            color="Status",
            color_discrete_map={
                "Healthy Stock": "#22C55E",
                "Low Stock": "#F59E0B",
                "Out of Stock": "#EF4444"
            }
        )

        fig.update_layout(height=370)

        st.plotly_chart(
            fig,
            use_container_width=True
        )

    st.subheader("Category-wise Inventory")

    categories = inventory["category_breakdown"]

    if categories:

        df = pd.DataFrame(categories)

        fig = px.bar(
            df,
            x="category",
            y="total_units",
            color="category",
            template="plotly_dark"
        )

        fig.update_layout(
            showlegend=False,
            xaxis_title="Product Category",
            yaxis_title="Available Units"
        )

        st.plotly_chart(
            fig,
            use_container_width=True
        )

    st.subheader("Priority Stock Alerts")

    alerts = api_request(
        "GET",
        INVENTORY_API,
        "/inventory/low-stock",
        params={"limit": 10}
    )

    if alerts is not None:
        table(alerts["alerts"])


# ==========================================
# PAGE 2: PRODUCT MANAGEMENT
# ==========================================

elif page == "Product Management":

    st.title("Product Management")

    view, add, update, delete = st.tabs([
        "Product Catalog",
        "Add Product",
        "Update Product",
        "Delete Product"
    ])

    with view:

        col1, col2 = st.columns(2)

        search = col1.text_input(
            "Search product or SKU"
        )

        category = col2.selectbox(
            "Category",
            category_options()
        )

        page_size = st.selectbox(
            "Records per page",
            [10, 20, 50, 100],
            index=1,
            key="product_size"
        )

        params = {
            "search": search,
            "category": (
                "" if category == "All"
                else category
            ),
            "limit": page_size,
            "offset": 0
        }

        result = api_request(
            "GET",
            PRODUCT_API,
            "/products",
            params=params
        )

        if result is not None:

            st.caption(
                f"{result['total']:,} matching products"
            )

            offset = page_offset(
                result["total"],
                page_size,
                "product_page"
            )

            if offset:

                params["offset"] = offset

                result = api_request(
                    "GET",
                    PRODUCT_API,
                    "/products",
                    params=params
                )

            if result is not None:
                table(result["products"])

    with add:

        st.subheader("Register New Product")

        with st.form("create_product"):

            sku = st.text_input("Unique SKU")

            name = st.text_input("Product Name")

            category = st.text_input("Category")

            price = st.number_input(
                "Selling Price (INR)",
                min_value=0.0,
                step=1.0
            )

            submitted = st.form_submit_button(
                "Create Product"
            )

            if submitted:

                if not all([
                    sku.strip(),
                    name.strip(),
                    category.strip()
                ]):

                    st.warning(
                        "Please fill all required fields."
                    )

                else:

                    result = api_request(
                        "POST",
                        PRODUCT_API,
                        "/products",
                        payload={
                            "sku": sku.strip(),
                            "name": name.strip(),
                            "category": category.strip(),
                            "price": price
                        }
                    )

                    if result is not None:

                        show_success(
                            "Product created successfully."
                        )

    with update:

        st.subheader("Update Product Details")

        sku = st.text_input(
            "Enter existing SKU",
            key="update_sku"
        )

        if st.button("Find Product"):

            st.session_state["edit_product"] = (
                api_request(
                    "GET",
                    PRODUCT_API,
                    f"/products/{sku.strip()}"
                )
            )

        product = st.session_state.get(
            "edit_product"
        )

        if product:

            st.caption(
                f"Editing SKU: {product['sku']}"
            )

            with st.form("update_product"):

                name = st.text_input(
                    "Name",
                    value=product["name"]
                )

                category = st.text_input(
                    "Product Category",
                    value=product["category"]
                )

                price = st.number_input(
                    "Price",
                    value=float(product["price"]),
                    min_value=0.0
                )

                if st.form_submit_button(
                    "Save Changes"
                ):

                    result = api_request(
                        "PUT",
                        PRODUCT_API,
                        f"/products/{product['sku']}",
                        payload={
                            "name": name,
                            "category": category,
                            "price": price
                        }
                    )

                    if result is not None:

                        st.session_state.pop(
                            "edit_product", None
                        )

                        show_success(
                            "Product updated successfully."
                        )

    with delete:

        st.warning(
            "Products with existing inventory "
            "or order records cannot be deleted."
        )

        with st.form("delete_product"):

            sku = st.text_input(
                "SKU to Delete"
            )

            confirm = st.checkbox(
                "I confirm the deletion."
            )

            submitted = st.form_submit_button(
                "Delete Product"
            )

            if submitted:

                if not confirm or not sku.strip():

                    st.warning(
                        "Enter the SKU and confirm."
                    )

                else:

                    result = api_request(
                        "DELETE",
                        PRODUCT_API,
                        f"/products/{sku.strip()}"
                    )

                    if result is not None:

                        show_success(
                            "Product deleted successfully."
                        )


# ==========================================
# PAGE 3: INVENTORY MANAGEMENT
# ==========================================

elif page == "Inventory Management":

    st.title("Inventory Management")

    view, movement, reorder, alerts = st.tabs([
        "Inventory Catalog",
        "Stock Movement",
        "Reorder Settings",
        "Stock Alerts"
    ])

    with view:

        col1, col2, col3 = st.columns(3)

        search = col1.text_input(
            "Search SKU or Product"
        )

        category = col2.selectbox(
            "Product Category",
            category_options(),
            key="inventory_category"
        )

        status_label = col3.selectbox(
            "Stock Status",
            [
                "All",
                "Low Stock",
                "Out of Stock",
                "Available"
            ]
        )

        status_map = {
            "All": "all",
            "Low Stock": "low",
            "Out of Stock": "out",
            "Available": "available"
        }

        page_size = st.selectbox(
            "Records per page",
            [20, 50, 100],
            key="inventory_size"
        )

        params = {
            "search": search,
            "category": (
                "" if category == "All"
                else category
            ),
            "status": status_map[status_label],
            "limit": page_size,
            "offset": 0
        }

        result = api_request(
            "GET",
            INVENTORY_API,
            "/inventory",
            params=params
        )

        if result is not None:

            st.caption(
                f"{result['total']:,} matching records"
            )

            offset = page_offset(
                result["total"],
                page_size,
                "inventory_page"
            )

            if offset:

                params["offset"] = offset

                result = api_request(
                    "GET",
                    INVENTORY_API,
                    "/inventory",
                    params=params
                )

            if result is not None:
                table(result["inventory"])

    with movement:

        st.subheader("Manage Stock Movement")

        with st.form("stock_movement"):

            sku = st.text_input(
                "Product SKU"
            )

            operation = st.radio(
                "Movement Type",
                ["Stock In", "Stock Out"],
                horizontal=True
            )

            quantity = st.number_input(
                "Quantity",
                min_value=1,
                max_value=100000,
                step=1
            )

            if st.form_submit_button(
                "Submit Stock Movement"
            ):

                endpoint = (
                    "/inventory/stock-in"
                    if operation == "Stock In"
                    else "/inventory/stock-out"
                )

                result = api_request(
                    "POST",
                    INVENTORY_API,
                    endpoint,
                    payload={
                        "sku": sku.strip(),
                        "quantity": int(quantity)
                    }
                )

                if result is not None:

                    remaining = result[
                        "inventory"
                    ]["quantity"]

                    show_success(
                        f"Stock updated. "
                        f"Current quantity: {remaining}"
                    )

    with reorder:

        st.subheader(
            "Configure Replenishment Threshold"
        )

        with st.form("reorder_settings"):

            sku = st.text_input(
                "Product SKU",
                key="reorder_sku"
            )

            level = st.number_input(
                "New Reorder Level",
                min_value=0,
                max_value=100000,
                step=1
            )

            if st.form_submit_button(
                "Update Reorder Level"
            ):

                result = api_request(
                    "PUT",
                    INVENTORY_API,
                    f"/inventory/{sku.strip()}/reorder-level",
                    payload={
                        "reorder_level": int(level)
                    }
                )

                if result is not None:

                    show_success(
                        "Reorder level updated."
                    )

    with alerts:

        st.subheader("Replenishment Alerts")

        result = api_request(
            "GET",
            INVENTORY_API,
            "/inventory/low-stock",
            params={"limit": 1000}
        )

        if result is not None:

            st.metric(
                "Returned Stock Alerts",
                result["returned_alerts"]
            )

            table(result["alerts"])


# ==========================================
# PAGE 4: ORDER MANAGEMENT
# ==========================================

elif page == "Order Management":

    st.title("Order Management")

    history, create = st.tabs([
        "Order History",
        "Place New Order"
    ])

    with history:

        col1, col2 = st.columns(2)

        sku_filter = col1.text_input(
            "Filter by SKU"
        )

        status = col2.selectbox(
            "Order Status",
            ["All", "CONFIRMED", "PENDING", "FAILED"]
        )

        page_size = st.selectbox(
            "Orders per page",
            [20, 50, 100]
        )

        params = {
            "sku": sku_filter,
            "status": "" if status == "All" else status,
            "limit": page_size,
            "offset": 0
        }

        result = api_request(
            "GET",
            ORDER_API,
            "/orders",
            params=params
        )

        if result is not None:

            st.caption(
                f"{result['total']:,} matching orders"
            )

            offset = page_offset(
                result["total"],
                page_size,
                "order_page"
            )

            if offset:

                params["offset"] = offset

                result = api_request(
                    "GET",
                    ORDER_API,
                    "/orders",
                    params=params
                )

            if result is not None:
                table(result["orders"])

    with create:

        st.subheader("Create Customer Order")

        sku = st.text_input(
            "Enter Product SKU",
            key="new_order_sku"
        )

        quantity = st.number_input(
            "Order Quantity",
            min_value=1,
            max_value=100000,
            step=1
        )

        if sku.strip():

            product = api_request(
                "GET",
                PRODUCT_API,
                f"/products/{sku.strip()}"
            )

            stock = api_request(
                "GET",
                INVENTORY_API,
                f"/inventory/{sku.strip()}"
            )

            if product and stock:

                col1, col2, col3 = st.columns(3)

                col1.metric(
                    "Product",
                    product["name"]
                )

                col2.metric(
                    "Available Stock",
                    stock["quantity"]
                )

                col3.metric(
                    "Order Value",
                    money(
                        float(product["price"])
                        * quantity
                    )
                )

                insufficient = (
                    quantity > stock["quantity"]
                )

                if insufficient:

                    st.warning(
                        "Insufficient available stock."
                    )

                if st.button(
                    "Confirm Order",
                    disabled=insufficient,
                    type="primary"
                ):

                    result = api_request(
                        "POST",
                        ORDER_API,
                        "/orders",
                        payload={
                            "sku": sku.strip(),
                            "quantity": int(quantity)
                        }
                    )

                    if result is not None:

                        order = result["order"]

                        show_success(
                            f"Order #{order['order_id']} "
                            f"confirmed. Remaining stock: "
                            f"{result['remaining_stock']}"
                        )


# ==========================================
# PAGE 5: BUSINESS ANALYTICS
# ==========================================

elif page == "Business Analytics":

    st.title("Business Analytics")

    st.caption(
        "Data-driven inventory and sales decisions"
    )

    summary = api_request(
        "GET",
        ORDER_API,
        "/orders/summary"
    )

    if summary is None:
        st.stop()

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Total Revenue",
        compact_money(summary["total_revenue"])
    )

    col2.metric(
        "Units Sold",
        f"{summary['total_units_sold']:,}"
    )

    col3.metric(
        "Average Order Value",
        money(summary["average_order_value"])
    )

    monthly = api_request(
        "GET",
        ORDER_API,
        "/orders/monthly-sales"
    )

    if monthly:

        df = pd.DataFrame(monthly)

        df["revenue"] = pd.to_numeric(
            df["revenue"]
        )

        st.subheader("Historical Sales Revenue")

        fig = px.bar(
            df,
            x="month",
            y="revenue",
            template="plotly_dark",
            color="revenue",
            color_continuous_scale="Blues"
        )

        st.plotly_chart(
            fig,
            use_container_width=True
        )

        st.subheader("Monthly Units Sold")

        fig = px.area(
            df,
            x="month",
            y="units_sold",
            template="plotly_dark"
        )

        st.plotly_chart(
            fig,
            use_container_width=True
        )

    st.subheader("Top Selling Products")

    top = api_request(
        "GET",
        ORDER_API,
        "/orders/top-products",
        params={"limit": 10}
    )

    if top:

        df = pd.DataFrame(top)

        fig = px.bar(
            df.sort_values("units_sold"),
            x="units_sold",
            y="name",
            orientation="h",
            color="category",
            template="plotly_dark"
        )

        st.plotly_chart(
            fig,
            use_container_width=True
        )

        table(top)

    st.subheader("Order Status Distribution")

    status_df = pd.DataFrame({
        "Status": [
            "Confirmed",
            "Pending",
            "Failed"
        ],
        "Orders": [
            summary["confirmed_orders"],
            summary["pending_orders"],
            summary["failed_orders"]
        ]
    })

    fig = px.pie(
        status_df,
        values="Orders",
        names="Status",
        hole=0.5,
        template="plotly_dark"
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )


# ==========================================
# PAGE 6: SYSTEM HEALTH
# ==========================================

elif page == "System Health":

    st.title("System Health Monitor")

    st.caption(
        "Independent microservice availability"
    )

    services = {
        "Product Service": PRODUCT_API,
        "Inventory Service": INVENTORY_API,
        "Order Service": ORDER_API
    }

    healthy_count = 0

    for name, url in services.items():

        healthy = service_health(url)

        healthy_count += int(healthy)

        with st.container(border=True):

            col1, col2 = st.columns([3, 1])

            col1.subheader(name)

            if healthy:
                col2.success("Healthy")
            else:
                col2.error("Unavailable")

            st.code(url, language=None)

            st.caption(
                "Health endpoint: /health | "
                "Metrics endpoint: /metrics"
            )

    st.metric(
        "Healthy Services",
        f"{healthy_count}/{len(services)}"
    )

    st.info(
        "Detailed performance monitoring will be "
        "integrated using Prometheus and Grafana."
    )


# ==========================================
# FOOTER
# ==========================================

st.divider()

st.caption(
    "StockFlow AI | Cloud-Native Inventory Management "
    "| Digital Transformation-I | Group 6"
)
