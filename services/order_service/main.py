
import os
from contextlib import contextmanager

import psycopg2
from psycopg2.extras import RealDictCursor
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field
from prometheus_fastapi_instrumentator import Instrumentator

load_dotenv()

app = FastAPI(
    title="StockFlow AI - Order Service",
    description="Order processing and sales analytics",
    version="1.0.0"
)

Instrumentator().instrument(app).expose(app)


# ==========================================
# DATABASE CONNECTION
# ==========================================

@contextmanager
def get_connection():

    connection = psycopg2.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=os.getenv("DB_PORT", "5432"),
        database=os.getenv(
            "POSTGRES_DB", "stockflow_db"
        ),
        user=os.getenv(
            "POSTGRES_USER", "stockflow"
        ),
        password=os.environ["POSTGRES_PASSWORD"],
        connect_timeout=5
    )

    try:
        yield connection
        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


# ==========================================
# ORDER VALIDATION
# ==========================================

class OrderCreate(BaseModel):

    sku: str = Field(
        min_length=1,
        max_length=30
    )

    quantity: int = Field(
        gt=0,
        le=100000
    )


# ==========================================
# ROOT
# ==========================================

@app.get("/")
def root():

    return {
        "application": "StockFlow AI",
        "service": "Order Service",
        "version": "1.0.0",
        "documentation": "/docs"
    }


# ==========================================
# HEALTH CHECK
# ==========================================

@app.get("/health")
def health_check():

    try:

        with get_connection() as connection:

            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")

        return {
            "service": "order-service",
            "status": "healthy",
            "database": "connected"
        }

    except (psycopg2.Error, KeyError):

        raise HTTPException(
            status_code=503,
            detail="Database unavailable"
        )


# ==========================================
# PLACE ORDER
# ==========================================

@app.post("/orders", status_code=201)
def create_order(order: OrderCreate):

    with get_connection() as connection:

        with connection.cursor(
            cursor_factory=RealDictCursor
        ) as cursor:

            # Step 1: Validate product

            cursor.execute("""
                SELECT sku, name, price

                FROM product_service.products

                WHERE sku = %s

                FOR KEY SHARE
            """, (order.sku,))

            product = cursor.fetchone()

            if not product:

                raise HTTPException(
                    status_code=404,
                    detail="Product not found"
                )

            # Step 2: Calculate order amount

            total_amount = (
                product["price"] * order.quantity
            )

            if total_amount > 9999999999.99:

                raise HTTPException(
                    status_code=422,
                    detail="Order amount exceeds limit"
                )

            # Step 3: Atomic stock deduction

            cursor.execute("""
                UPDATE inventory_service.inventory

                SET
                    quantity = quantity - %s,
                    updated_at = CURRENT_TIMESTAMP

                WHERE sku = %s
                AND quantity >= %s

                RETURNING quantity
            """, (
                order.quantity,
                order.sku,
                order.quantity
            ))

            inventory = cursor.fetchone()

            if not inventory:

                raise HTTPException(
                    status_code=409,
                    detail="Insufficient available stock"
                )

            # Step 4: Save confirmed order

            cursor.execute("""
                INSERT INTO order_service.orders
                    (
                        sku,
                        quantity,
                        total_amount,
                        status
                    )

                VALUES (%s, %s, %s, 'CONFIRMED')

                RETURNING *
            """, (
                order.sku,
                order.quantity,
                total_amount
            ))

            created_order = cursor.fetchone()

    return {
        "message": "Order placed successfully",
        "order": created_order,
        "product_name": product["name"],
        "remaining_stock": inventory["quantity"]
    }


# ==========================================
# ORDER HISTORY
# ==========================================

@app.get("/orders")
def get_orders(
    sku: str = "",
    status: str = Query(
        "",
        pattern="^(|PENDING|CONFIRMED|FAILED)$"
    ),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0)
):

    conditions = []
    parameters = []

    if sku:

        conditions.append("o.sku = %s")
        parameters.append(sku)

    if status:

        conditions.append("o.status = %s")
        parameters.append(status)

    where_clause = ""

    if conditions:

        where_clause = (
            " WHERE " + " AND ".join(conditions)
        )

    with get_connection() as connection:

        with connection.cursor(
            cursor_factory=RealDictCursor
        ) as cursor:

            cursor.execute(
                """
                SELECT COUNT(*) AS total
                FROM order_service.orders o
                """
                + where_clause,
                parameters
            )

            total = cursor.fetchone()["total"]

            cursor.execute(
                """
                SELECT
                    o.order_id,
                    o.sku,
                    p.name AS product_name,
                    o.quantity,
                    o.total_amount,
                    o.status,
                    o.created_at

                FROM order_service.orders o

                LEFT JOIN product_service.products p
                    ON o.sku = p.sku
                """
                + where_clause
                + """
                ORDER BY
                    o.created_at DESC,
                    o.order_id DESC

                LIMIT %s OFFSET %s
                """,
                parameters + [limit, offset]
            )

            orders = cursor.fetchall()

    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "orders": orders
    }


# ==========================================
# BUSINESS SUMMARY
# ==========================================

@app.get("/orders/summary")
def order_summary():

    with get_connection() as connection:

        with connection.cursor(
            cursor_factory=RealDictCursor
        ) as cursor:

            cursor.execute("""
                SELECT
                    COUNT(*) AS total_orders,

                    COUNT(*) FILTER (
                        WHERE status = 'CONFIRMED'
                    ) AS confirmed_orders,

                    COUNT(*) FILTER (
                        WHERE status = 'PENDING'
                    ) AS pending_orders,

                    COUNT(*) FILTER (
                        WHERE status = 'FAILED'
                    ) AS failed_orders,

                    COALESCE(
                        SUM(total_amount) FILTER (
                            WHERE status = 'CONFIRMED'
                        ), 0
                    ) AS total_revenue,

                    COALESCE(
                        SUM(quantity) FILTER (
                            WHERE status = 'CONFIRMED'
                        ), 0
                    ) AS total_units_sold,

                    COALESCE(
                        ROUND(
                            AVG(total_amount) FILTER (
                                WHERE status = 'CONFIRMED'
                            ), 2
                        ), 0
                    ) AS average_order_value

                FROM order_service.orders
            """)

            summary = cursor.fetchone()

    return summary


# ==========================================
# MONTHLY SALES
# ==========================================

@app.get("/orders/monthly-sales")
def monthly_sales():

    with get_connection() as connection:

        with connection.cursor(
            cursor_factory=RealDictCursor
        ) as cursor:

            cursor.execute("""
                SELECT
                    TO_CHAR(
                        created_at,
                        'YYYY-MM'
                    ) AS month,

                    COUNT(*) AS total_orders,

                    SUM(quantity) AS units_sold,

                    SUM(total_amount) AS revenue

                FROM order_service.orders

                WHERE status = 'CONFIRMED'

                GROUP BY 1
                ORDER BY 1
            """)

            return cursor.fetchall()


# ==========================================
# TOP SELLING PRODUCTS
# ==========================================

@app.get("/orders/top-products")
def top_products(
    limit: int = Query(10, ge=1, le=100)
):

    with get_connection() as connection:

        with connection.cursor(
            cursor_factory=RealDictCursor
        ) as cursor:

            cursor.execute("""
                SELECT
                    o.sku,
                    p.name,
                    p.category,
                    SUM(o.quantity) AS units_sold,
                    SUM(o.total_amount) AS revenue

                FROM order_service.orders o

                JOIN product_service.products p
                    ON o.sku = p.sku

                WHERE o.status = 'CONFIRMED'

                GROUP BY
                    o.sku,
                    p.name,
                    p.category

                ORDER BY units_sold DESC, o.sku

                LIMIT %s
            """, (limit,))

            return cursor.fetchall()


# ==========================================
# INDIVIDUAL ORDER
# ==========================================

@app.get("/orders/{order_id}")
def get_order(order_id: int):

    with get_connection() as connection:

        with connection.cursor(
            cursor_factory=RealDictCursor
        ) as cursor:

            cursor.execute("""
                SELECT
                    o.*,
                    p.name AS product_name

                FROM order_service.orders o

                LEFT JOIN product_service.products p
                    ON o.sku = p.sku

                WHERE o.order_id = %s
            """, (order_id,))

            order = cursor.fetchone()

    if not order:

        raise HTTPException(
            status_code=404,
            detail="Order not found"
        )

    return order

