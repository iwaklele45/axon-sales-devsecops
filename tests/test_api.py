"""API and security header tests for Axon Sales Analytics."""

from decimal import Decimal
from typing import Any

from app.main import app, get_db
from fastapi.testclient import TestClient
from pymysql import OperationalError


class StubDatabase:
    """Deterministic in-memory stub mimicking classicmodels query responses."""

    def __init__(self, fail_db: bool = False) -> None:
        self.fail_db = fail_db
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    def ping(self) -> bool:
        return not self.fail_db

    def fetch_one(self, sql: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
        self.calls.append((sql, params))
        if self.fail_db:
            raise OperationalError(2003, "Can't connect to MySQL server")
        return {
            "total_customers": 122,
            "total_orders": 326,
            "shipped_orders": 303,
            "total_payments": Decimal("8853839.23"),
            "total_products": 110,
            "total_product_lines": 7,
        }

    def fetch_all(self, sql: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        self.calls.append((sql, params))
        if self.fail_db:
            raise OperationalError(2003, "Can't connect to MySQL server")
        if "FROM payments" in sql:
            return [
                {
                    "year": 2004,
                    "month_num": 11,
                    "month_name": "November",
                    "total_amount": Decimal("857191.99"),
                    "payment_count": 25,
                }
            ]
        if "FROM products" in sql:
            return [
                {
                    "product_code": "S18_3232",
                    "product_name": "1992 Ferrari 360 Spider red",
                    "product_line": "Classic Cars",
                    "total_quantity": 1808,
                    "total_revenue": Decimal("276839.98"),
                }
            ]
        if "tier" in sql:
            return [
                {
                    "tier": "High Credit Limit",
                    "customer_count": 48,
                    "avg_credit_limit": Decimal("104500.00"),
                }
            ]
        return [
            {
                "order_number": 10414,
                "status": "On Hold",
                "order_date": "2005-05-06",
                "customer_number": 362,
                "customer_name": "Gifts4AllAges.com",
                "total_products": 14,
                "total_price": Decimal("50806.85"),
            }
        ]


def test_health_and_security_headers() -> None:
    client = TestClient(app)
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"
    assert res.headers["X-Content-Type-Options"] == "nosniff"
    assert res.headers["X-Frame-Options"] == "DENY"
    assert "object-src 'none'" in res.headers["Content-Security-Policy"]
    assert "base-uri 'none'" in res.headers["Content-Security-Policy"]


def test_dashboard_html_served_safely() -> None:
    client = TestClient(app)
    res = client.get("/")
    assert res.status_code == 200
    assert "Axon Sales Analytics" in res.text
    assert "<script src=\"/static/app.js\" defer></script>" in res.text


def test_analytics_endpoints_return_expected_payloads() -> None:
    stub = StubDatabase()
    app.dependency_overrides[get_db] = lambda: stub
    try:
        client = TestClient(app)

        summary = client.get("/api/v1/summary")
        assert summary.status_code == 200
        assert summary.json()["total_customers"] == 122
        assert summary.headers["Cache-Control"] == "no-store"

        monthly = client.get("/api/v1/sales/monthly?year=2004")
        assert monthly.status_code == 200
        assert monthly.json()["year"] == 2004
        assert monthly.json()["items"][0]["month_name"] == "November"

        products = client.get("/api/v1/products/top?limit=5&product_line=Classic%20Cars")
        assert products.status_code == 200
        assert products.json()["items"][0]["product_code"] == "S18_3232"

        orders = client.get("/api/v1/orders?status=On%20Hold")
        assert orders.status_code == 200
        assert orders.json()["items"][0]["order_number"] == 10414
    finally:
        app.dependency_overrides.clear()


def test_rejects_sqli_and_invalid_inputs() -> None:
    stub = StubDatabase()
    app.dependency_overrides[get_db] = lambda: stub
    try:
        client = TestClient(app)
        assert client.get("/api/v1/sales/monthly?year=1800").status_code == 422
        sqli_payload = "Classic';DROP TABLE orders;--"
        assert client.get(f"/api/v1/products/top?product_line={sqli_payload}").status_code == 422
        assert client.get("/api/v1/orders?status=HACKED").status_code == 422
    finally:
        app.dependency_overrides.clear()


def test_db_failure_does_not_leak_internals() -> None:
    stub = StubDatabase(fail_db=True)
    app.dependency_overrides[get_db] = lambda: stub
    try:
        client = TestClient(app)
        res = client.get("/api/v1/summary")
        assert res.status_code == 503
        assert res.json() == {"detail": "Database service temporarily unavailable"}
        assert "MySQL" not in res.text
    finally:
        app.dependency_overrides.clear()


def test_metrics_endpoint_exposes_prometheus_format() -> None:
    client = TestClient(app)
    res = client.get("/metrics")
    assert res.status_code == 200
    assert "axon_http_requests_total" in res.text


def test_request_id_is_validated_before_being_trusted() -> None:
    client = TestClient(app)

    spoofed = "bad id with spaces"
    res = client.get("/health", headers={"X-Request-ID": spoofed})
    assert res.headers["X-Request-ID"] != spoofed
    assert len(res.headers["X-Request-ID"]) == 36

    trusted = "abc-123"
    res = client.get("/health", headers={"X-Request-ID": trusted})
    assert res.headers["X-Request-ID"] == trusted
