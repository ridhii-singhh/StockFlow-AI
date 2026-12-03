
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
    title="StockFlow AI - Inventory Service",
    description="Inventory management and stock analytics",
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
# DATA VALIDATION
# ==========================================

class StockMovement(BaseModel):

    sku: str = Field(
        min_length=1,
        max_length=30
    )

    quantity: int = Field(
        gt=0,
        le=100000
    )


class ReorderUpdate(BaseModel):

    reorder_level: int = Field(
        ge=0,
        le=100000
    )


# ==========================================
# ROOT
# ==========================================

@app.get("/")
def root():

    return {
        "application": "StockFlow AI",
        "service": "Inventory Service",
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
            "service": "inventory-service",
            "status": "healthy",
            "database": "connected"
        }

    except (psycopg2.Error, KeyError):

        raise HTTPException(
            status_code=503,
            detail="Database unavailable"
        )


# ==========================================
# GET INVENTORY
# ==========================================

@app.get("/inventory")
def get_inventory(
    search: str = "",
    category: str = "",
    status: str = Query(
        "all",
        pattern="^(all|low|out|available)$"
    ),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0)
):

    conditions = []
    parameters = []

    if search:

        conditions.append(
            "(p.name ILIKE %s OR i.sku ILIKE %s)"
        )

        parameters.extend([
            f"%{search}%",
            f"%{search}%"
        ])

    if category:

        conditions.append("p.category = %s")
        parameters.append(category)

    if status == "low":

        conditions.append(
            "i.quantity > 0 "
            "AND i.quantity <= i.reorder_level"
        )

    elif status == "out":

        conditions.append("i.quantity = 0")

    elif status == "available":

        conditions.append(
            "i.quantity > i.reorder_level"
        )

    where_clause = ""

    if conditions:
        where_clause = (
            " WHERE " + " AND ".join(conditions)
        )

    base_query = """
        FROM inventory_service.inventory i
        JOIN product_service.products p
            ON i.sku = p.sku
    """

    with get_connection() as connection:

        with connection.cursor(
            cursor_factory=RealDictCursor
        ) as cursor:

            cursor.execute(
                "SELECT COUNT(*) AS total "
                + base_query
                + where_clause,
                parameters
            )

            total = cursor.fetchone()["total"]

            cursor.execute(
                """
                SELECT
                    i.sku,
                    p.name,
                    p.category,
                    p.price,
                    i.quantity,
                    i.reorder_level,
                    i.updated_at,

                    CASE
                        WHEN i.quantity = 0
                            THEN 'Out of Stock'
                        WHEN i.quantity <= i.reorder_level
                            THEN 'Low Stock'
                        ELSE 'In Stock'
                    END AS stock_status,

                    p.price * i.quantity
                        AS inventory_value
                """
                + base_query
                + where_clause
                + " ORDER BY i.sku "
                  "LIMIT %s OFFSET %s",
                parameters + [limit, offset]
            )

            records = cursor.fetchall()

    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "inventory": records
    }


# ==========================================
# INVENTORY SUMMARY
# ==========================================

@app.get("/inventory/summary")
def inventory_summary():

    with get_connection() as connection:

        with connection.cursor(
            cursor_factory=RealDictCursor
        ) as cursor:

            cursor.execute("""
                SELECT
                    COUNT(*) AS total_skus,

                    COALESCE(
                        SUM(i.quantity), 0
                    ) AS total_units,

                    COUNT(*) FILTER (
                        WHERE i.quantity = 0
                    ) AS out_of_stock,

                    COUNT(*) FILTER (
                        WHERE i.quantity > 0
                        AND i.quantity <= i.reorder_level
                    ) AS low_stock,

                    COUNT(*) FILTER (
                        WHERE i.quantity > i.reorder_level
                    ) AS healthy_stock,

                    COALESCE(
                        SUM(i.quantity * p.price), 0
                    ) AS inventory_value

                FROM inventory_service.inventory i

                JOIN product_service.products p
                    ON i.sku = p.sku
            """)

            summary = cursor.fetchone()

            cursor.execute("""
                SELECT
                    p.category,
                    COUNT(*) AS total_skus,
                    SUM(i.quantity) AS total_units,
                    SUM(i.quantity * p.price)
                        AS inventory_value

                FROM inventory_service.inventory i

                JOIN product_service.products p
                    ON i.sku = p.sku

                GROUP BY p.category
                ORDER BY p.category
            """)

            categories = cursor.fetchall()

    return {
        "summary": summary,
        "category_breakdown": categories
    }


# ==========================================
# LOW STOCK ALERTS
# ==========================================

@app.get("/inventory/low-stock")
def low_stock_alerts(
    limit: int = Query(100, ge=1, le=1000)
):

    with get_connection() as connection:

        with connection.cursor(
            cursor_factory=RealDictCursor
        ) as cursor:

            cursor.execute("""
                SELECT
                    i.sku,
                    p.name,
                    p.category,
                    i.quantity,
                    i.reorder_level,

                    GREATEST(
                        i.reorder_level - i.quantity,
                        0
                    ) AS stock_shortfall

                FROM inventory_service.inventory i

                JOIN product_service.products p
                    ON i.sku = p.sku

                WHERE i.quantity <= i.reorder_level

                ORDER BY i.quantity ASC, i.sku

                LIMIT %s
            """, (limit,))

            alerts = cursor.fetchall()

    return {
        "returned_alerts": len(alerts),
        "alerts": alerts
    }


# ==========================================
# INDIVIDUAL PRODUCT STOCK
# ==========================================

@app.get("/inventory/{sku}")
def get_stock(sku: str):

    with get_connection() as connection:

        with connection.cursor(
            cursor_factory=RealDictCursor
        ) as cursor:

            cursor.execute("""
                SELECT *
                FROM inventory_service.inventory
                WHERE sku = %s
            """, (sku,))

            record = cursor.fetchone()

    if not record:

        raise HTTPException(
            status_code=404,
            detail="Inventory record not found"
        )

    return record


# ==========================================
# STOCK IN
# ==========================================

@app.post("/inventory/stock-in")
def stock_in(movement: StockMovement):

    with get_connection() as connection:

        with connection.cursor(
            cursor_factory=RealDictCursor
        ) as cursor:

            cursor.execute("""
                SELECT sku
                FROM product_service.products
                WHERE sku = %s
                FOR KEY SHARE
            """, (movement.sku,))

            if not cursor.fetchone():

                raise HTTPException(
                    status_code=404,
                    detail="Product does not exist"
                )

            cursor.execute("""
                INSERT INTO inventory_service.inventory
                    AS current_stock
                    (sku, quantity, reorder_level)

                VALUES (%s, %s, 10)

                ON CONFLICT (sku)
                DO UPDATE SET

                    quantity =
                        current_stock.quantity
                        + EXCLUDED.quantity,

                    updated_at = CURRENT_TIMESTAMP

                RETURNING *
            """, (
                movement.sku,
                movement.quantity
            ))

            record = cursor.fetchone()

    return {
        "message": "Stock added successfully",
        "inventory": record
    }


# ==========================================
# STOCK OUT
# ==========================================

@app.post("/inventory/stock-out")
def stock_out(movement: StockMovement):

    with get_connection() as connection:

        with connection.cursor(
            cursor_factory=RealDictCursor
        ) as cursor:

            cursor.execute("""
                UPDATE inventory_service.inventory

                SET
                    quantity = quantity - %s,
                    updated_at = CURRENT_TIMESTAMP

                WHERE sku = %s
                AND quantity >= %s

                RETURNING *
            """, (
                movement.quantity,
                movement.sku,
                movement.quantity
            ))

            record = cursor.fetchone()

            if not record:

                cursor.execute("""
                    SELECT sku
                    FROM inventory_service.inventory
                    WHERE sku = %s
                """, (movement.sku,))

                if not cursor.fetchone():

                    raise HTTPException(
                        status_code=404,
                        detail="Inventory record not found"
                    )

                raise HTTPException(
                    status_code=409,
                    detail="Insufficient stock"
                )

    return {
        "message": "Stock removed successfully",
        "inventory": record
    }


# ==========================================
# UPDATE REORDER LEVEL
# ==========================================

@app.put("/inventory/{sku}/reorder-level")
def update_reorder_level(
    sku: str,
    data: ReorderUpdate
):

    with get_connection() as connection:

        with connection.cursor(
            cursor_factory=RealDictCursor
        ) as cursor:

            cursor.execute("""
                UPDATE inventory_service.inventory

                SET
                    reorder_level = %s,
                    updated_at = CURRENT_TIMESTAMP

                WHERE sku = %s

                RETURNING *
            """, (
                data.reorder_level,
                sku
            ))

            record = cursor.fetchone()

            if not record:

                raise HTTPException(
                    status_code=404,
                    detail="Inventory record not found"
                )

    return {
        "message": "Reorder level updated",
        "inventory": record
    }
