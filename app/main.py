"""FastAPI application for Axon Sales Analytics with security & observability."""

import json
import logging
import re
import time
import uuid
from enum import Enum
from pathlib import Path
from typing import Annotated, Any

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from pymysql import MySQLError

from app import queries
from app.config import Settings, get_settings
from app.db import DatabaseClient
from app.ratelimit import SlidingWindowLimiter

logger = logging.getLogger("axon_sales")
if not logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(handler)
logger.setLevel(logging.INFO)

REQUEST_COUNT = Counter(
    "axon_http_requests_total",
    "Total HTTP requests processed",
    ["method", "path", "status"],
)
REQUEST_LATENCY = Histogram(
    "axon_http_request_duration_seconds",
    "HTTP request latency in seconds",
    ["method", "path"],
)
DB_ERROR_COUNT = Counter(
    "axon_db_errors_total",
    "Total database errors encountered",
    ["endpoint"],
)

STATIC_DIR = Path(__file__).parent / "static"
REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9._:-]{1,64}$")


class OrderStatus(str, Enum):
    """Allowed classicmodels order statuses."""

    SHIPPED = "Shipped"
    RESOLVED = "Resolved"
    CANCELLED = "Cancelled"
    ON_HOLD = "On Hold"
    DISPUTED = "Disputed"
    IN_PROCESS = "In Process"


class Continent(str, Enum):
    """Allowed geographic continent filter values."""

    AFRICA = "Africa"
    ASIA = "Asia"
    EUROPE = "Europe"
    NORTH_AMERICA = "North America"
    OCEANIA = "Oceania"


YearQuery = Annotated[int | None, Query(ge=2000, le=2100)]
ContinentQuery = Annotated[Continent | None, Query()]
CountryQuery = Annotated[
    str | None,
    Query(min_length=2, max_length=50, pattern=r"^[A-Za-z ]+$"),
]
ProductLineQuery = Annotated[
    str | None,
    Query(min_length=2, max_length=50, pattern=r"^[A-Za-z0-9 &\-]+$"),
]


def get_db(settings: Annotated[Settings, Depends(get_settings)]) -> DatabaseClient:
    """FastAPI dependency returning a DatabaseClient."""
    return DatabaseClient(settings)


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()
    limiter = SlidingWindowLimiter(settings.rate_limit_per_minute)
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        docs_url="/docs" if settings.app_env != "production" else None,
        redoc_url=None,
    )

    if STATIC_DIR.exists():
        app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @app.middleware("http")
    async def security_and_observability_middleware(request: Request, call_next: Any) -> Response:
        incoming_id = request.headers.get("X-Request-ID", "")
        request_id = incoming_id if REQUEST_ID_PATTERN.match(incoming_id) else str(uuid.uuid4())
        start = time.perf_counter()
        status_code = 500
        try:
            if request.url.path.startswith("/api/"):
                client_key = request.client.host if request.client else "unknown"
                allowed, retry_after = limiter.allow(client_key)
                if not allowed:
                    status_code = 429
                    response: Response = JSONResponse(
                        status_code=429,
                        content={"detail": "Too many requests"},
                        headers={"Retry-After": str(retry_after)},
                    )
                else:
                    response = await call_next(request)
                    status_code = response.status_code
            else:
                response = await call_next(request)
                status_code = response.status_code
        finally:
            duration = time.perf_counter() - start
            path = request.url.path
            REQUEST_COUNT.labels(request.method, path, str(status_code)).inc()
            REQUEST_LATENCY.labels(request.method, path).observe(duration)
            logger.info(
                json.dumps(
                    {
                        "event": "http_request",
                        "request_id": request_id,
                        "method": request.method,
                        "path": path,
                        "status_code": status_code,
                        "duration_ms": round(duration * 1000, 2),
                    }
                )
            )

        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), geolocation=(), microphone=()"
        response.headers["Cross-Origin-Opener-Policy"] = "same-origin-allow-popups"
        response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "style-src 'self'; "
            "script-src 'self'; "
            "img-src 'self' data:; "
            "object-src 'none'; "
            "base-uri 'none'; "
            "frame-ancestors 'none'; "
            "form-action 'self'"
        )
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        elif request.url.path == "/" or request.url.path.startswith("/static/"):
            response.headers["Cache-Control"] = "no-cache"
        return response

    @app.exception_handler(MySQLError)
    async def db_exception_handler(request: Request, exc: MySQLError) -> JSONResponse:
        DB_ERROR_COUNT.labels(request.url.path).inc()
        logger.error(
            json.dumps(
                {
                    "event": "db_error",
                    "path": request.url.path,
                    "error": type(exc).__name__,
                }
            )
        )
        return JSONResponse(
            status_code=503,
            content={"detail": "Database service temporarily unavailable"},
        )

    @app.get("/", include_in_schema=False)
    def dashboard_page() -> FileResponse:
        index_file = STATIC_DIR / "index.html"
        if not index_file.exists():
            raise HTTPException(status_code=404, detail="Dashboard UI not found")
        return FileResponse(index_file)

    @app.get("/health")
    def health(cfg: Annotated[Settings, Depends(get_settings)]) -> dict[str, str]:
        return {"status": "ok", "env": cfg.app_env, "version": cfg.app_version}

    @app.get("/ready")
    def ready(db: Annotated[DatabaseClient, Depends(get_db)]) -> dict[str, str]:
        if not db.ping():
            raise HTTPException(status_code=503, detail="Database readiness check failed")
        return {"status": "ready"}

    @app.get("/metrics", include_in_schema=False)
    def metrics() -> Response:
        return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)

    @app.get("/api/v1/summary")
    def api_summary(db: Annotated[DatabaseClient, Depends(get_db)]) -> dict[str, Any]:
        return queries.get_kpi_summary(db)

    @app.get("/api/v1/sales/monthly")
    def api_monthly_sales(
        db: Annotated[DatabaseClient, Depends(get_db)],
        year: Annotated[int | None, Query(ge=2000, le=2100)] = None,
    ) -> dict[str, Any]:
        rows = queries.get_monthly_sales(db, year=year)
        return {"year": year, "items": rows}

    @app.get("/api/v1/products/top")
    def api_top_products(
        db: Annotated[DatabaseClient, Depends(get_db)],
        limit: Annotated[int, Query(ge=1, le=50)] = 10,
        product_line: Annotated[
            str | None,
            Query(min_length=2, max_length=50, pattern=r"^[A-Za-z0-9 &\-]+$"),
        ] = None,
    ) -> dict[str, Any]:
        rows = queries.get_top_products(db, limit=limit, product_line=product_line)
        return {"limit": limit, "product_line": product_line, "items": rows}

    @app.get("/api/v1/customers/credit-tiers")
    def api_credit_tiers(db: Annotated[DatabaseClient, Depends(get_db)]) -> dict[str, Any]:
        return {"items": queries.get_credit_limit_tiers(db)}

    @app.get("/api/v1/orders")
    def api_orders_by_status(
        db: Annotated[DatabaseClient, Depends(get_db)],
        status: Annotated[OrderStatus, Query()] = OrderStatus.ON_HOLD,
    ) -> dict[str, Any]:
        rows = queries.get_orders_by_status(db, status=status.value)
        return {"status": status.value, "items": rows}

    @app.get("/api/v1/report/overview")
    def api_report_overview(
        db: Annotated[DatabaseClient, Depends(get_db)],
        year: YearQuery = None,
        continent: ContinentQuery = None,
        country: CountryQuery = None,
        product_line: ProductLineQuery = None,
    ) -> dict[str, Any]:
        return queries.get_executive_overview(
            db,
            year=year,
            continent=continent.value if continent else None,
            country=country,
            product_line=product_line,
        )

    @app.get("/api/v1/report/products")
    def api_report_products(
        db: Annotated[DatabaseClient, Depends(get_db)],
        year: YearQuery = None,
        continent: ContinentQuery = None,
        country: CountryQuery = None,
        product_line: ProductLineQuery = None,
    ) -> dict[str, Any]:
        return queries.get_product_analytics(
            db,
            year=year,
            continent=continent.value if continent else None,
            country=country,
            product_line=product_line,
        )

    @app.get("/api/v1/report/growth")
    def api_report_growth(
        db: Annotated[DatabaseClient, Depends(get_db)],
        continent: ContinentQuery = None,
        country: CountryQuery = None,
        product_line: ProductLineQuery = None,
    ) -> dict[str, Any]:
        return queries.get_growth_analytics(
            db,
            continent=continent.value if continent else None,
            country=country,
            product_line=product_line,
        )

    return app


app = create_app()
