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


def test_executive_overview_parameterizes_all_filters() -> None:
    db = CaptureDB()
    queries.get_executive_overview(
        db,  # type: ignore[arg-type]
        year=2004,
        continent="CustomContinent",
        country="Germany",
        product_line="Classic Cars",
    )
    sql, params = db.executed[0]
    assert sql.count("%s") == 8
    assert "2004" not in sql
    assert "CustomContinent" not in sql
    assert "Germany" not in sql
    assert "Classic Cars" not in sql
    assert params == (
        2004,
        2004,
        "CustomContinent",
        "CustomContinent",
        "Germany",
        "Germany",
        "Classic Cars",
        "Classic Cars",
    )


def test_add_growth_rates_computes_pct() -> None:
    rows = [
        {"year": 2003, "total_sales": 100.0},
        {"year": 2004, "total_sales": 150.0},
        {"year": 2005, "total_sales": 75.0},
    ]
    out = queries._add_growth_rates(rows, "prev_year_sales", "yoy_growth_pct")
    assert out[0]["yoy_growth_pct"] is None
    assert out[1]["yoy_growth_pct"] == 50.0
    assert out[2]["yoy_growth_pct"] == -50.0
