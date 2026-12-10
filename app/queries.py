"""Parameterized SQL analytics queries derived from Axon SQL.sql."""

from decimal import Decimal
from typing import Any

from app.db import DatabaseClient


def _serialize_row(row: dict[str, Any]) -> dict[str, Any]:
    """Convert Decimal values to float for JSON serialization."""
    return {
        k: float(v) if isinstance(v, Decimal) else v
        for k, v in row.items()
    }


def get_kpi_summary(db: DatabaseClient) -> dict[str, Any]:
    """Return high-level KPI metrics across classicmodels tables."""
    sql = """
        SELECT
            (SELECT COUNT(DISTINCT customerNumber) FROM customers) AS total_customers,
            (SELECT COUNT(DISTINCT orderNumber) FROM orders) AS total_orders,
            (SELECT COUNT(orderNumber) FROM orders WHERE status = 'Shipped') AS shipped_orders,
            (SELECT COALESCE(SUM(amount), 0) FROM payments) AS total_payments,
            (SELECT COUNT(DISTINCT productCode) FROM products) AS total_products,
            (SELECT COUNT(DISTINCT productLine) FROM productlines) AS total_product_lines
    """
    row = db.fetch_one(sql) or {}
    return _serialize_row(row)


def get_monthly_sales(db: DatabaseClient, year: int | None = None) -> list[dict[str, Any]]:
    """Return monthly payments and order volume, optionally filtered by year."""
    base_sql = """
        SELECT
            YEAR(paymentDate) AS year,
            MONTH(paymentDate) AS month_num,
            MONTHNAME(paymentDate) AS month_name,
            ROUND(SUM(amount), 2) AS total_amount,
            COUNT(*) AS payment_count
        FROM payments
    """
    params: tuple[Any, ...] = ()
    if year is not None:
        base_sql += " WHERE YEAR(paymentDate) = %s"
        params = (year,)
    base_sql += """
        GROUP BY YEAR(paymentDate), MONTH(paymentDate), MONTHNAME(paymentDate)
        ORDER BY year ASC, month_num ASC
    """
    return [_serialize_row(r) for r in db.fetch_all(base_sql, params)]


def get_top_products(
    db: DatabaseClient,
    limit: int = 10,
    product_line: str | None = None,
) -> list[dict[str, Any]]:
    """Return top selling products ranked by total ordered quantity."""
    sql = """
        SELECT
            p.productCode AS product_code,
            p.productName AS product_name,
            p.productLine AS product_line,
            SUM(od.quantityOrdered) AS total_quantity,
            ROUND(SUM(od.quantityOrdered * od.priceEach), 2) AS total_revenue
        FROM products p
        INNER JOIN orderdetails od ON p.productCode = od.productCode
    """
    params: list[Any] = []
    if product_line:
        sql += " WHERE p.productLine = %s"
        params.append(product_line)
    sql += """
        GROUP BY p.productCode, p.productName, p.productLine
        ORDER BY total_quantity DESC
        LIMIT %s
    """
    params.append(limit)
    return [_serialize_row(r) for r in db.fetch_all(sql, tuple(params))]


def get_credit_limit_tiers(db: DatabaseClient) -> list[dict[str, Any]]:
    """Group customers into credit limit tiers without boundary gaps."""
    sql = """
        SELECT
            CASE
                WHEN creditLimit <= 10000 THEN 'Low Credit Limit'
                WHEN creditLimit > 10000 AND creditLimit <= 75000 THEN 'Medium Credit Limit'
                ELSE 'High Credit Limit'
            END AS tier,
            COUNT(*) AS customer_count,
            ROUND(AVG(creditLimit), 2) AS avg_credit_limit
        FROM customers
        GROUP BY tier
        ORDER BY avg_credit_limit ASC
    """
    return [_serialize_row(r) for r in db.fetch_all(sql)]


def get_orders_by_status(db: DatabaseClient, status: str = "On Hold") -> list[dict[str, Any]]:
    """Return orders filtered by a validated order status."""
    sql = """
        SELECT
            o.orderNumber AS order_number,
            o.status AS status,
            o.orderDate AS order_date,
            c.customerNumber AS customer_number,
            c.customerName AS customer_name,
            COUNT(od.productCode) AS total_products,
            ROUND(SUM(od.quantityOrdered * od.priceEach), 2) AS total_price
        FROM orders o
        INNER JOIN customers c ON o.customerNumber = c.customerNumber
        INNER JOIN orderdetails od ON o.orderNumber = od.orderNumber
        WHERE o.status = %s
        GROUP BY o.orderNumber, o.status, o.orderDate, c.customerNumber, c.customerName
        ORDER BY o.orderDate DESC
    """
    rows = db.fetch_all(sql, (status,))
    result: list[dict[str, Any]] = []
    for row in rows:
        serialized = _serialize_row(row)
        if serialized.get("order_date") is not None:
            serialized["order_date"] = str(serialized["order_date"])
        result.append(serialized)
    return result
