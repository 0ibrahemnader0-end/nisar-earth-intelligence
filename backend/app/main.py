from contextlib import asynccontextmanager
import logging
from pathlib import Path
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .api import availability, geocode, health, jobs, services
from .core.config import get_settings
from .core.logging import RequestIDMiddleware, setup_logging
from .data.auth import earthdata_auth
from .models.database import init_db

logger = logging.getLogger("app.main")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan context: initialize database tables and Earthdata auth."""
    # 1. Setup structured logging
    setup_logging()
    logger.info("Initializing NISAR Earth Intelligence API backend...")

    # 2. Initialize database schemas
    try:
        await init_db()
        logger.info("SQLite database tables initialized successfully.")
    except Exception as exc:
        logger.error(f"Failed to initialize database: {exc}")

    # 3. Attempt initial Earthdata authentication
    try:
        auth_ok = earthdata_auth.authenticate()
        if auth_ok:
            logger.info("NASA Earthdata / ASF DAAC authentication successful.")
        else:
            logger.warning(f"NASA Earthdata auth status: {earthdata_auth.status}")
    except Exception as exc:
        logger.warning(f"Initial Earthdata authentication attempt threw exception: {exc}")

    yield

    logger.info("NISAR Earth Intelligence API shutting down.")


settings = get_settings()

app = FastAPI(
    title="NISAR Earth Intelligence API",
    description="Operational processing platform for NASA-ISRO Synthetic Aperture Radar (NISAR) satellite observations.",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# Attach Request ID middleware
app.add_middleware(RequestIDMiddleware)

# Configure CORS
origins = [
    settings.FRONTEND_ORIGIN,
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:3000",
]
# Remove duplicates and empty strings
origins = list({o for o in origins if o})

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID", "Content-Disposition"],
)

# Include all API routers under the /api prefix
app.include_router(health.router, prefix="/api")
app.include_router(services.router, prefix="/api")
app.include_router(geocode.router, prefix="/api")
app.include_router(availability.router, prefix="/api")
app.include_router(jobs.router, prefix="/api")

# Mount static files directory for raster overlays
cache_overlay_path = Path(settings.DATA_CACHE_DIR) / "overlays"
cache_overlay_path.mkdir(parents=True, exist_ok=True)
app.mount(
    "/static/overlays",
    StaticFiles(directory=str(cache_overlay_path)),
    name="overlays",
)


@app.get("/", tags=["Root"])
async def root():
    """Root entry point providing service metadata and documentation link."""
    return {
        "name": "NISAR Earth Intelligence API",
        "status": "operational",
        "satellite": "NISAR (Launched July 2025)",
        "docs": "/docs",
        "health": "/api/health",
    }
