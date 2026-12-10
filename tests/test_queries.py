"""Verify parameterized query usage across analytics query module."""

from typing import Any

from app import queries


class CaptureDB:
    def __init__(self) -> None:
        self.executed: list[tuple[str, tuple[Any, ...]]] = []

    def fetch_one(self, sql: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
        self.executed.append((sql, params))
        return {}

    def fetch_all(self, sql: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        self.executed.append((sql, params))
        return []


def test_monthly_sales_parameterizes_year() -> None:
    db = CaptureDB()
    queries.get_monthly_sales(db, year=2004)  # type: ignore[arg-type]
    sql, params = db.executed[0]
    assert "%s" in sql
    assert "2004" not in sql
    assert params == (2004,)


def test_top_products_parameterizes_product_line_and_limit() -> None:
    db = CaptureDB()
    queries.get_top_products(db, limit=5, product_line="Vintage Cars")  # type: ignore[arg-type]
    sql, params = db.executed[0]
    assert sql.count("%s") == 2
    assert "Vintage Cars" not in sql
    assert params == ("Vintage Cars", 5)
