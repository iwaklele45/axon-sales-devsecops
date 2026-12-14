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


def _sales_filter_params(
    year: int | None = None,
    continent: str | None = None,
    country: str | None = None,
    product_line: str | None = None,
) -> tuple[Any, ...]:
    """Return bound parameter tuple for static optional BI filters."""
    return (
        year,
        year,
        continent,
        continent,
        country,
        country,
        product_line,
        product_line,
    )


def _add_growth_rates(
    rows: list[dict[str, Any]],
    prev_key: str,
    pct_key: str,
) -> list[dict[str, Any]]:
    """Compute previous-period sales and percentage growth in Python."""
    enriched: list[dict[str, Any]] = []
    prev_sales: float | None = None
    for row in rows:
        item = dict(row)
        current_sales = float(item.get("total_sales") or 0.0)
        item[prev_key] = prev_sales
        if prev_sales and prev_sales > 0:
            item[pct_key] = round(((current_sales - prev_sales) / prev_sales) * 100.0, 2)
        else:
            item[pct_key] = None
        enriched.append(item)
        prev_sales = current_sales
    return enriched


def get_executive_overview(
    db: DatabaseClient,
    year: int | None = None,
    continent: str | None = None,
    country: str | None = None,
    product_line: str | None = None,
) -> dict[str, Any]:
    """Return Page 1 BI KPIs, geography breakdowns, and yearly sales/profit."""
    params = _sales_filter_params(year, continent, country, product_line)

    kpi_sql = """
        SELECT
            ROUND(COALESCE(SUM(od.quantityOrdered * od.priceEach), 0), 2) AS total_sales,
            ROUND(
                COALESCE(SUM(od.quantityOrdered * (od.priceEach - p.buyPrice)), 0),
                2
            ) AS total_profit,
            COUNT(DISTINCT c.customerNumber) AS total_customers,
            COUNT(DISTINCT o.orderNumber) AS total_orders,
            (SELECT COUNT(DISTINCT productCode) FROM products) AS total_products,
            (SELECT COUNT(DISTINCT employeeNumber) FROM employees) AS total_employees
        FROM customers c
        LEFT JOIN orders o ON c.customerNumber = o.customerNumber
        LEFT JOIN orderdetails od ON o.orderNumber = od.orderNumber
        LEFT JOIN products p ON od.productCode = p.productCode
        WHERE (%s IS NULL OR YEAR(o.orderDate) = %s)
          AND (%s IS NULL OR (
              CASE
                  WHEN TRIM(c.country) IN ('USA', 'Canada') THEN 'North America'
                  WHEN TRIM(c.country) IN ('Australia', 'New Zealand') THEN 'Oceania'
                  WHEN TRIM(c.country) = 'South Africa' THEN 'Africa'
                  WHEN TRIM(c.country) IN (
                      'Singapore', 'Japan', 'Hong Kong', 'Philippines', 'Israel', 'Russia'
                  ) THEN 'Asia'
                  ELSE 'Europe'
              END
          ) = %s)
          AND (%s IS NULL OR TRIM(c.country) = %s)
          AND (%s IS NULL OR p.productLine = %s)
    """
    kpis = _serialize_row(db.fetch_one(kpi_sql, params) or {})

    continent_sql = """
        SELECT
            CASE
                WHEN TRIM(c.country) IN ('USA', 'Canada') THEN 'North America'
                WHEN TRIM(c.country) IN ('Australia', 'New Zealand') THEN 'Oceania'
                WHEN TRIM(c.country) = 'South Africa' THEN 'Africa'
                WHEN TRIM(c.country) IN (
                    'Singapore', 'Japan', 'Hong Kong', 'Philippines', 'Israel', 'Russia'
                ) THEN 'Asia'
                ELSE 'Europe'
            END AS continent,
            COUNT(DISTINCT c.customerNumber) AS customer_count
        FROM customers c
        LEFT JOIN orders o ON c.customerNumber = o.customerNumber
        LEFT JOIN orderdetails od ON o.orderNumber = od.orderNumber
        LEFT JOIN products p ON od.productCode = p.productCode
        WHERE (%s IS NULL OR YEAR(o.orderDate) = %s)
          AND (%s IS NULL OR (
              CASE
                  WHEN TRIM(c.country) IN ('USA', 'Canada') THEN 'North America'
                  WHEN TRIM(c.country) IN ('Australia', 'New Zealand') THEN 'Oceania'
                  WHEN TRIM(c.country) = 'South Africa' THEN 'Africa'
                  WHEN TRIM(c.country) IN (
                      'Singapore', 'Japan', 'Hong Kong', 'Philippines', 'Israel', 'Russia'
                  ) THEN 'Asia'
                  ELSE 'Europe'
              END
          ) = %s)
          AND (%s IS NULL OR TRIM(c.country) = %s)
          AND (%s IS NULL OR p.productLine = %s)
        GROUP BY continent
        ORDER BY customer_count DESC, continent ASC
    """
    customers_by_continent = [_serialize_row(r) for r in db.fetch_all(continent_sql, params)]

    top_countries_sql = """
        SELECT
            TRIM(c.country) AS country,
            ROUND(SUM(od.quantityOrdered * od.priceEach), 2) AS total_sales,
            COUNT(DISTINCT c.customerNumber) AS customer_count
        FROM orders o
        INNER JOIN customers c ON o.customerNumber = c.customerNumber
        INNER JOIN orderdetails od ON o.orderNumber = od.orderNumber
        INNER JOIN products p ON od.productCode = p.productCode
        WHERE (%s IS NULL OR YEAR(o.orderDate) = %s)
          AND (%s IS NULL OR (
              CASE
                  WHEN TRIM(c.country) IN ('USA', 'Canada') THEN 'North America'
                  WHEN TRIM(c.country) IN ('Australia', 'New Zealand') THEN 'Oceania'
                  WHEN TRIM(c.country) = 'South Africa' THEN 'Africa'
                  WHEN TRIM(c.country) IN (
                      'Singapore', 'Japan', 'Hong Kong', 'Philippines', 'Israel', 'Russia'
                  ) THEN 'Asia'
                  ELSE 'Europe'
              END
          ) = %s)
          AND (%s IS NULL OR TRIM(c.country) = %s)
          AND (%s IS NULL OR p.productLine = %s)
        GROUP BY TRIM(c.country)
        ORDER BY total_sales DESC
        LIMIT 5
    """
    top_countries = [_serialize_row(r) for r in db.fetch_all(top_countries_sql, params)]

    yearly_sql = """
        SELECT
            YEAR(o.orderDate) AS year,
            ROUND(SUM(od.quantityOrdered * od.priceEach), 2) AS total_sales,
            ROUND(SUM(od.quantityOrdered * (od.priceEach - p.buyPrice)), 2) AS total_profit,
            COUNT(DISTINCT o.orderNumber) AS order_count
        FROM orders o
        INNER JOIN customers c ON o.customerNumber = c.customerNumber
        INNER JOIN orderdetails od ON o.orderNumber = od.orderNumber
        INNER JOIN products p ON od.productCode = p.productCode
        WHERE (%s IS NULL OR YEAR(o.orderDate) = %s)
          AND (%s IS NULL OR (
              CASE
                  WHEN TRIM(c.country) IN ('USA', 'Canada') THEN 'North America'
                  WHEN TRIM(c.country) IN ('Australia', 'New Zealand') THEN 'Oceania'
                  WHEN TRIM(c.country) = 'South Africa' THEN 'Africa'
                  WHEN TRIM(c.country) IN (
                      'Singapore', 'Japan', 'Hong Kong', 'Philippines', 'Israel', 'Russia'
                  ) THEN 'Asia'
                  ELSE 'Europe'
              END
          ) = %s)
          AND (%s IS NULL OR TRIM(c.country) = %s)
          AND (%s IS NULL OR p.productLine = %s)
        GROUP BY YEAR(o.orderDate)
        ORDER BY year ASC
    """
    sales_by_year = [_serialize_row(r) for r in db.fetch_all(yearly_sql, params)]

    cust_country_sql = """
        SELECT
            TRIM(c.country) AS country,
            COUNT(DISTINCT c.customerNumber) AS customer_count
        FROM customers c
        LEFT JOIN orders o ON c.customerNumber = o.customerNumber
        LEFT JOIN orderdetails od ON o.orderNumber = od.orderNumber
        LEFT JOIN products p ON od.productCode = p.productCode
        WHERE (%s IS NULL OR YEAR(o.orderDate) = %s)
          AND (%s IS NULL OR (
              CASE
                  WHEN TRIM(c.country) IN ('USA', 'Canada') THEN 'North America'
                  WHEN TRIM(c.country) IN ('Australia', 'New Zealand') THEN 'Oceania'
                  WHEN TRIM(c.country) = 'South Africa' THEN 'Africa'
                  WHEN TRIM(c.country) IN (
                      'Singapore', 'Japan', 'Hong Kong', 'Philippines', 'Israel', 'Russia'
                  ) THEN 'Asia'
                  ELSE 'Europe'
              END
          ) = %s)
          AND (%s IS NULL OR TRIM(c.country) = %s)
          AND (%s IS NULL OR p.productLine = %s)
        GROUP BY TRIM(c.country)
        ORDER BY customer_count DESC, country ASC
        LIMIT 6
    """
    customers_by_country = [_serialize_row(r) for r in db.fetch_all(cust_country_sql, params)]

    countries_sql = "SELECT DISTINCT TRIM(country) AS country FROM customers ORDER BY country ASC"
    countries = [str(r["country"]) for r in db.fetch_all(countries_sql) if r.get("country")]

    return {
        "kpis": kpis,
        "customers_by_continent": customers_by_continent,
        "top_countries": top_countries,
        "sales_by_year": sales_by_year,
        "customers_by_country": customers_by_country,
        "countries": countries,
    }


def get_product_analytics(
    db: DatabaseClient,
    year: int | None = None,
    continent: str | None = None,
    country: str | None = None,
    product_line: str | None = None,
) -> dict[str, Any]:
    """Return Page 2 BI analytics: monthly orders, product lines, vendors, and top products."""
    params = _sales_filter_params(year, continent, country, product_line)

    monthly_orders_sql = """
        SELECT
            MONTH(o.orderDate) AS month_num,
            LEFT(MONTHNAME(o.orderDate), 3) AS month_short,
            COUNT(DISTINCT o.orderNumber) AS order_count,
            ROUND(SUM(od.quantityOrdered * od.priceEach), 2) AS total_sales
        FROM orders o
        INNER JOIN customers c ON o.customerNumber = c.customerNumber
        INNER JOIN orderdetails od ON o.orderNumber = od.orderNumber
        INNER JOIN products p ON od.productCode = p.productCode
        WHERE (%s IS NULL OR YEAR(o.orderDate) = %s)
          AND (%s IS NULL OR (
              CASE
                  WHEN TRIM(c.country) IN ('USA', 'Canada') THEN 'North America'
                  WHEN TRIM(c.country) IN ('Australia', 'New Zealand') THEN 'Oceania'
                  WHEN TRIM(c.country) = 'South Africa' THEN 'Africa'
                  WHEN TRIM(c.country) IN (
                      'Singapore', 'Japan', 'Hong Kong', 'Philippines', 'Israel', 'Russia'
                  ) THEN 'Asia'
                  ELSE 'Europe'
              END
          ) = %s)
          AND (%s IS NULL OR TRIM(c.country) = %s)
          AND (%s IS NULL OR p.productLine = %s)
        GROUP BY MONTH(o.orderDate), LEFT(MONTHNAME(o.orderDate), 3)
        ORDER BY month_num ASC
    """
    orders_by_month = [_serialize_row(r) for r in db.fetch_all(monthly_orders_sql, params)]

    line_sql = """
        SELECT
            p.productLine AS product_line,
            ROUND(SUM(od.quantityOrdered * od.priceEach), 2) AS total_sales,
            ROUND(SUM(od.quantityOrdered * (od.priceEach - p.buyPrice)), 2) AS total_profit,
            COUNT(DISTINCT o.orderNumber) AS order_count
        FROM orders o
        INNER JOIN customers c ON o.customerNumber = c.customerNumber
        INNER JOIN orderdetails od ON o.orderNumber = od.orderNumber
        INNER JOIN products p ON od.productCode = p.productCode
        WHERE (%s IS NULL OR YEAR(o.orderDate) = %s)
          AND (%s IS NULL OR (
              CASE
                  WHEN TRIM(c.country) IN ('USA', 'Canada') THEN 'North America'
                  WHEN TRIM(c.country) IN ('Australia', 'New Zealand') THEN 'Oceania'
                  WHEN TRIM(c.country) = 'South Africa' THEN 'Africa'
                  WHEN TRIM(c.country) IN (
                      'Singapore', 'Japan', 'Hong Kong', 'Philippines', 'Israel', 'Russia'
                  ) THEN 'Asia'
                  ELSE 'Europe'
              END
          ) = %s)
          AND (%s IS NULL OR TRIM(c.country) = %s)
          AND (%s IS NULL OR p.productLine = %s)
        GROUP BY p.productLine
        ORDER BY total_sales DESC
    """
    sales_by_product_line = [_serialize_row(r) for r in db.fetch_all(line_sql, params)]

    vendor_sql = """
        SELECT
            p.productVendor AS vendor,
            ROUND(SUM(od.quantityOrdered * od.priceEach), 2) AS total_sales,
            SUM(od.quantityOrdered) AS total_quantity
        FROM orders o
        INNER JOIN customers c ON o.customerNumber = c.customerNumber
        INNER JOIN orderdetails od ON o.orderNumber = od.orderNumber
        INNER JOIN products p ON od.productCode = p.productCode
        WHERE (%s IS NULL OR YEAR(o.orderDate) = %s)
          AND (%s IS NULL OR (
              CASE
                  WHEN TRIM(c.country) IN ('USA', 'Canada') THEN 'North America'
                  WHEN TRIM(c.country) IN ('Australia', 'New Zealand') THEN 'Oceania'
                  WHEN TRIM(c.country) = 'South Africa' THEN 'Africa'
                  WHEN TRIM(c.country) IN (
                      'Singapore', 'Japan', 'Hong Kong', 'Philippines', 'Israel', 'Russia'
                  ) THEN 'Asia'
                  ELSE 'Europe'
              END
          ) = %s)
          AND (%s IS NULL OR TRIM(c.country) = %s)
          AND (%s IS NULL OR p.productLine = %s)
        GROUP BY p.productVendor
        ORDER BY total_sales DESC
        LIMIT 5
    """
    top_vendors = [_serialize_row(r) for r in db.fetch_all(vendor_sql, params)]

    top_products_sql = """
        SELECT
            p.productCode AS product_code,
            p.productName AS product_name,
            p.productLine AS product_line,
            SUM(od.quantityOrdered) AS total_quantity,
            ROUND(SUM(od.quantityOrdered * od.priceEach), 2) AS total_sales,
            ROUND(SUM(od.quantityOrdered * (od.priceEach - p.buyPrice)), 2) AS total_profit
        FROM orders o
        INNER JOIN customers c ON o.customerNumber = c.customerNumber
        INNER JOIN orderdetails od ON o.orderNumber = od.orderNumber
        INNER JOIN products p ON od.productCode = p.productCode
        WHERE (%s IS NULL OR YEAR(o.orderDate) = %s)
          AND (%s IS NULL OR (
              CASE
                  WHEN TRIM(c.country) IN ('USA', 'Canada') THEN 'North America'
                  WHEN TRIM(c.country) IN ('Australia', 'New Zealand') THEN 'Oceania'
                  WHEN TRIM(c.country) = 'South Africa' THEN 'Africa'
                  WHEN TRIM(c.country) IN (
                      'Singapore', 'Japan', 'Hong Kong', 'Philippines', 'Israel', 'Russia'
                  ) THEN 'Asia'
                  ELSE 'Europe'
              END
          ) = %s)
          AND (%s IS NULL OR TRIM(c.country) = %s)
          AND (%s IS NULL OR p.productLine = %s)
        GROUP BY p.productCode, p.productName, p.productLine
        ORDER BY total_sales DESC
        LIMIT 10
    """
    top_products = [_serialize_row(r) for r in db.fetch_all(top_products_sql, params)]

    return {
        "orders_by_month": orders_by_month,
        "sales_by_product_line": sales_by_product_line,
        "top_vendors": top_vendors,
        "top_products": top_products,
    }


def get_growth_analytics(
    db: DatabaseClient,
    continent: str | None = None,
    country: str | None = None,
    product_line: str | None = None,
) -> dict[str, Any]:
    """Return Page 3 BI analytics: YoY and MoM sales growth rates."""
    params = _sales_filter_params(None, continent, country, product_line)

    yoy_sql = """
        SELECT
            YEAR(o.orderDate) AS year,
            ROUND(SUM(od.quantityOrdered * od.priceEach), 2) AS total_sales,
            ROUND(SUM(od.quantityOrdered * (od.priceEach - p.buyPrice)), 2) AS total_profit
        FROM orders o
        INNER JOIN customers c ON o.customerNumber = c.customerNumber
        INNER JOIN orderdetails od ON o.orderNumber = od.orderNumber
        INNER JOIN products p ON od.productCode = p.productCode
        WHERE (%s IS NULL OR YEAR(o.orderDate) = %s)
          AND (%s IS NULL OR (
              CASE
                  WHEN TRIM(c.country) IN ('USA', 'Canada') THEN 'North America'
                  WHEN TRIM(c.country) IN ('Australia', 'New Zealand') THEN 'Oceania'
                  WHEN TRIM(c.country) = 'South Africa' THEN 'Africa'
                  WHEN TRIM(c.country) IN (
                      'Singapore', 'Japan', 'Hong Kong', 'Philippines', 'Israel', 'Russia'
                  ) THEN 'Asia'
                  ELSE 'Europe'
              END
          ) = %s)
          AND (%s IS NULL OR TRIM(c.country) = %s)
          AND (%s IS NULL OR p.productLine = %s)
        GROUP BY YEAR(o.orderDate)
        ORDER BY year ASC
    """
    yoy_rows = [_serialize_row(r) for r in db.fetch_all(yoy_sql, params)]
    yoy = _add_growth_rates(yoy_rows, "prev_year_sales", "yoy_growth_pct")

    mom_sql = """
        SELECT
            YEAR(o.orderDate) AS year,
            MONTH(o.orderDate) AS month_num,
            LEFT(MONTHNAME(o.orderDate), 3) AS month_short,
            ROUND(SUM(od.quantityOrdered * od.priceEach), 2) AS total_sales
        FROM orders o
        INNER JOIN customers c ON o.customerNumber = c.customerNumber
        INNER JOIN orderdetails od ON o.orderNumber = od.orderNumber
        INNER JOIN products p ON od.productCode = p.productCode
        WHERE (%s IS NULL OR YEAR(o.orderDate) = %s)
          AND (%s IS NULL OR (
              CASE
                  WHEN TRIM(c.country) IN ('USA', 'Canada') THEN 'North America'
                  WHEN TRIM(c.country) IN ('Australia', 'New Zealand') THEN 'Oceania'
                  WHEN TRIM(c.country) = 'South Africa' THEN 'Africa'
                  WHEN TRIM(c.country) IN (
                      'Singapore', 'Japan', 'Hong Kong', 'Philippines', 'Israel', 'Russia'
                  ) THEN 'Asia'
                  ELSE 'Europe'
              END
          ) = %s)
          AND (%s IS NULL OR TRIM(c.country) = %s)
          AND (%s IS NULL OR p.productLine = %s)
        GROUP BY YEAR(o.orderDate), MONTH(o.orderDate), LEFT(MONTHNAME(o.orderDate), 3)
        ORDER BY year ASC, month_num ASC
    """
    mom_rows = [_serialize_row(r) for r in db.fetch_all(mom_sql, params)]
    mom = _add_growth_rates(mom_rows, "prev_month_sales", "mom_growth_pct")

    return {"yoy": yoy, "mom": mom}
