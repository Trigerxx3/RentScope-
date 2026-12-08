"""FastAPI application factory and route registration."""

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.api.errors import register_exception_handlers
from src.api.routes import (
    amenities,
    compare,
    feedback,
    localities,
    methodology,
    search,
    workplaces,
)
from src.config import get_settings


def create_app() -> FastAPI:
    """Create and configure the BLR Rent Finder FastAPI application."""
    settings = get_settings()
    app = FastAPI(
        title="BLR Rent Finder API",
        version="0.1.0",
        description=(
            "Explainable Bengaluru locality rental value ranking API — combining asking rent per sq ft, "
            "commute duration, OpenStreetMap 1.5km amenities, and operational Namma Metro proximity."
        ),
    )

    origins = [
        origin.strip()
        for origin in settings.cors_origins.split(",")
        if origin.strip()
    ]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins or ["*"],
        allow_credentials=True,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)

    # Bundle all core routes so both `/api/v1/*` and root `/*` resolve cleanly
    api_router = APIRouter()
    api_router.include_router(workplaces.router)
    api_router.include_router(search.router)
    api_router.include_router(localities.router)
    api_router.include_router(amenities.router)
    api_router.include_router(compare.router)
    api_router.include_router(methodology.router)
    api_router.include_router(feedback.router)

    app.include_router(api_router, prefix="/api/v1")
    app.include_router(api_router, include_in_schema=False)

    return app


app = create_app()
