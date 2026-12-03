
import os
from contextlib import contextmanager
from decimal import Decimal

import psycopg2
from psycopg2.extras import RealDictCursor

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field
from prometheus_fastapi_instrumentator import Instrumentator

load_dotenv()

app = FastAPI(
    title="StockFlow AI - Product Service",
    description="Cloud-native product management microservice",
    version="1.0.0"
)

# ==========================================
# PROMETHEUS MONITORING
# ==========================================

Instrumentator().instrument(app).expose(app)


# ==========================================
# DATABASE CONNECTION
# ==========================================

@contextmanager
def get_connection():
    connection = psycopg2.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=os.getenv("DB_PORT", "5432"),
        database=os.getenv("POSTGRES_DB", "stockflow_db"),
        user=os.getenv("POSTGRES_USER", "stockflow"),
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
# PYDANTIC DATA VALIDATION
# ==========================================

class ProductCreate(BaseModel):

    sku: str = Field(
        min_length=1,
        max_length=30
    )

    name: str = Field(
        min_length=1,
        max_length=150
    )

    category: str = Field(
        min_length=1,
        max_length=100
    )

    price: Decimal = Field(
        ge=0,
        max_digits=12,
        decimal_places=2
    )


class ProductUpdate(BaseModel):

    name: str = Field(
        min_length=1,
        max_length=150
    )

    category: str = Field(
        min_length=1,
        max_length=100
    )

    price: Decimal = Field(
        ge=0,
        max_digits=12,
        decimal_places=2
    )


# ==========================================
# ROOT ENDPOINT
# ==========================================

@app.get("/")
def root():

    return {
        "application": "StockFlow AI",
        "service": "Product Service",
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
            "service": "product-service",
            "status": "healthy",
            "database": "connected"
        }

    except (psycopg2.Error, KeyError):

        raise HTTPException(
            status_code=503,
            detail="Database unavailable"
        )


# ==========================================
# GET PRODUCTS: SEARCH, FILTER, PAGINATION
# ==========================================

@app.get("/products")
def get_products(
    search: str = "",
    category: str = "",
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0)
):

    conditions = []
    parameters = []

    if search:

        conditions.append(
            "(name ILIKE %s OR sku ILIKE %s)"
        )

        parameters.extend([
            f"%{search}%",
            f"%{search}%"
        ])

    if category:

        conditions.append("category = %s")
        parameters.append(category)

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
                FROM product_service.products
                """ + where_clause,
                parameters
            )

            total = cursor.fetchone()["total"]

            cursor.execute(
                """
                SELECT sku, name, category,
                       price, created_at
                FROM product_service.products
                """
                + where_clause
                + " ORDER BY sku LIMIT %s OFFSET %s",
                parameters + [limit, offset]
            )

            products = cursor.fetchall()

    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "products": products
    }


# ==========================================
# GET PRODUCT CATEGORIES
# ==========================================

@app.get("/categories")
def get_categories():

    with get_connection() as connection:

        with connection.cursor(
            cursor_factory=RealDictCursor
        ) as cursor:

            cursor.execute("""
                SELECT category,
                       COUNT(*) AS product_count
                FROM product_service.products
                GROUP BY category
                ORDER BY category
            """)

            return cursor.fetchall()


# ==========================================
# GET SINGLE PRODUCT
# ==========================================

@app.get("/products/{sku}")
def get_product(sku: str):

    with get_connection() as connection:

        with connection.cursor(
            cursor_factory=RealDictCursor
        ) as cursor:

            cursor.execute("""
                SELECT sku, name, category,
                       price, created_at
                FROM product_service.products
                WHERE sku = %s
            """, (sku,))

            product = cursor.fetchone()

    if not product:

        raise HTTPException(
            status_code=404,
            detail="Product not found"
        )

    return product


# ==========================================
# CREATE PRODUCT
# ==========================================

@app.post("/products", status_code=201)
def create_product(product: ProductCreate):

    try:

        with get_connection() as connection:

            with connection.cursor(
                cursor_factory=RealDictCursor
            ) as cursor:

                cursor.execute("""
                    INSERT INTO product_service.products
                        (sku, name, category, price)
                    VALUES (%s, %s, %s, %s)
                    RETURNING *
                """, (
                    product.sku,
                    product.name,
                    product.category,
                    product.price
                ))

                result = cursor.fetchone()

        return {
            "message": "Product created successfully",
            "product": result
        }

    except psycopg2.errors.UniqueViolation:

        raise HTTPException(
            status_code=409,
            detail="SKU already exists"
        )


# ==========================================
# UPDATE PRODUCT
# ==========================================

@app.put("/products/{sku}")
def update_product(
    sku: str,
    product: ProductUpdate
):

    with get_connection() as connection:

        with connection.cursor(
            cursor_factory=RealDictCursor
        ) as cursor:

            cursor.execute("""
                UPDATE product_service.products
                SET name = %s,
                    category = %s,
                    price = %s
                WHERE sku = %s
                RETURNING *
            """, (
                product.name,
                product.category,
                product.price,
                sku
            ))

            result = cursor.fetchone()

            if not result:

                raise HTTPException(
                    status_code=404,
                    detail="Product not found"
                )

    return {
        "message": "Product updated successfully",
        "product": result
    }


# ==========================================
# DELETE UNREFERENCED PRODUCT
# ==========================================

@app.delete("/products/{sku}")
def delete_product(sku: str):

    with get_connection() as connection:

        with connection.cursor() as cursor:

            cursor.execute("""
                SELECT EXISTS (
                    SELECT 1
                    FROM inventory_service.inventory
                    WHERE sku = %s

                    UNION ALL

                    SELECT 1
                    FROM order_service.orders
                    WHERE sku = %s
                )
            """, (sku, sku))

            has_references = cursor.fetchone()[0]

            if has_references:

                raise HTTPException(
                    status_code=409,
                    detail=(
                        "Cannot delete a product "
                        "with inventory or order records"
                    )
                )

            cursor.execute("""
                DELETE FROM product_service.products
                WHERE sku = %s
                RETURNING sku
            """, (sku,))

            result = cursor.fetchone()

            if not result:

                raise HTTPException(
                    status_code=404,
                    detail="Product not found"
                )

    return {
        "message": "Product deleted successfully",
        "sku": sku
    }
