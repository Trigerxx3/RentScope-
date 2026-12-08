"""Centralized application configuration loaded from environment / .env."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Typed runtime configuration for pipeline and FastAPI backend."""

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Database (production/dev vs isolated test DB per Rule 3)
    database_url: str = Field(
        default="postgresql+psycopg://blr_user:blr_password@localhost:5432/blr_rent_finder"
    )
    test_database_url: str = Field(
        default="postgresql+psycopg://blr_user:blr_password@localhost:5432/blr_rent_finder_test"
    )

    # Active dataset default (Option 1B: magicbricks_2024)
    default_dataset_slug: str = Field(default="magicbricks_2024")

    # External APIs (free tiers / open endpoints)
    ors_api_key: str = Field(default="")
    osrm_base_url: str = Field(default="https://router.project-osrm.org")
    overpass_url: str = Field(default="https://overpass-api.de/api/interpreter")
    osm_user_agent: str = Field(
        default="BLR-Rent-Finder/1.0 (open-source relocation tool)"
    )

    # Default Value Score weights
    default_weight_rent: float = Field(default=0.35, ge=0.0)
    default_weight_commute: float = Field(default=0.35, ge=0.0)
    default_weight_amenity: float = Field(default=0.15, ge=0.0)
    default_weight_metro: float = Field(default=0.15, ge=0.0)

    # Server
    api_host: str = Field(default="0.0.0.0")
    api_port: int = Field(default=8000)
    cors_origins: str = Field(default="http://localhost:3000,http://127.0.0.1:3000")

    # Greater Bengaluru geographic bounding box (WGS84)
    blr_min_lat: float = 12.65
    blr_max_lat: float = 13.30
    blr_min_lng: float = 77.30
    blr_max_lng: float = 77.90

    # Residential listing plausibility bounds
    min_rent_inr: float = 3500.0
    max_rent_inr: float = 500000.0
    min_area_sqft: float = 200.0
    max_area_sqft: float = 8000.0
    min_rent_per_sqft: float = 5.0
    max_rent_per_sqft: float = 150.0

    # Confidence sample-size thresholds
    min_listings_high_confidence: int = 30
    min_listings_medium_confidence: int = 15
    min_listings_low_confidence: int = 3

    @property
    def http_user_agent(self) -> str:
        return self.osm_user_agent

    @property
    def data_dir(self) -> Path:
        return PROJECT_ROOT / "data"

    @property
    def raw_data_dir(self) -> Path:
        return self.data_dir / "raw"

    @property
    def reference_dir(self) -> Path:
        return self.data_dir / "reference"

    @property
    def reference_data_dir(self) -> Path:
        return self.reference_dir

    @property
    def cache_dir(self) -> Path:
        return self.data_dir / "cache"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached Settings singleton."""
    return Settings()
