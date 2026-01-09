"""FastAPI application entry point."""

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse

from .config import get_settings
from .routers import routes_router

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler."""
    settings = get_settings()
    logger.info(f"Starting {settings.app_name}")
    
    if not settings.trafikverket_api_key:
        logger.warning(
            "TRAFIKVERKET_API_KEY not set! Traffic data will not be available. "
            "Set it in your .env file."
        )
    
    yield
    
    logger.info(f"Shutting down {settings.app_name}")


# Create FastAPI app
settings = get_settings()
app = FastAPI(
    title=settings.app_name,
    description="Traffic route information using Trafikverket data",
    version="1.0.0",
    lifespan=lifespan,
)

# Include API routes
app.include_router(routes_router)

# Get the directory containing this file
APP_DIR = Path(__file__).parent
STATIC_DIR = APP_DIR / "static"


# Mount static files if directory exists
if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/")
async def root():
    """Serve the main frontend page."""
    index_path = STATIC_DIR / "index.html"
    if index_path.exists():
        return FileResponse(str(index_path))
    return {
        "message": "TrafikAPI is running",
        "docs": "/docs",
        "api": "/api/route?origin=Stockholm&destination=Uppsala",
    }


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Global exception handler for unhandled errors."""
    logger.exception(f"Unhandled error: {exc}")
    return JSONResponse(
        status_code=500,
        content={
            "detail": "An internal error occurred. Please try again.",
            "error_type": type(exc).__name__,
        },
    )
