"""Database connection helpers using parameterized queries only."""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import pymysql
from pymysql.cursors import DictCursor

from app.config import Settings


class DatabaseClient:
    """Thin MySQL wrapper enforcing read-safe timeouts and dict cursors."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    @contextmanager
    def connection(self) -> Iterator[pymysql.connections.Connection]:
        """Yield a PyMySQL connection and close it deterministically."""
        conn = pymysql.connect(
            host=self._settings.mysql_host,
            port=self._settings.mysql_port,
            user=self._settings.mysql_user,
            password=self._settings.mysql_password,
            database=self._settings.mysql_database,
            connect_timeout=self._settings.mysql_connect_timeout,
            read_timeout=10,
            write_timeout=10,
            charset="utf8mb4",
            cursorclass=DictCursor,
        )
        try:
            yield conn
        finally:
            conn.close()

    def fetch_all(self, sql: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        """Execute a parameterized SELECT query and return rows."""
        with self.connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(sql, params)
                return list(cursor.fetchall())

    def fetch_one(self, sql: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
        """Execute a parameterized SELECT query and return a single row."""
        with self.connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(sql, params)
                row = cursor.fetchone()
                return dict(row) if row is not None else None

    def ping(self) -> bool:
        """Verify database reachability."""
        row = self.fetch_one("SELECT 1 AS ok")
        return bool(row and row.get("ok") == 1)
