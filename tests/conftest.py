"""Pytest fixtures with strict isolation between test fixtures and production DB (Rule 3)."""

from collections.abc import Generator

import pytest
from sqlalchemy import Engine, text

from src.config import get_settings
from src.db.session import apply_schema, build_engine


@pytest.fixture(scope="session")
def test_db_engine() -> Generator[Engine, None, None]:
    """
    Isolated test PostgreSQL engine (`blr_rent_finder_test`).

    Synthetic/placeholder fixture rows ONLY ever touch this isolated database,
    never the user-facing `blr_rent_finder` database.
    """
    settings = get_settings()
    if "test" not in settings.test_database_url.lower():
        raise RuntimeError(
            f"Refusing to run destructive test fixtures against non-test DB: {settings.test_database_url}"
        )
    engine = build_engine(settings.test_database_url)
    apply_schema(engine)
    yield engine
    engine.dispose()


@pytest.fixture()
def clean_test_db(test_db_engine: Engine) -> Generator[Engine, None, None]:
    """Truncate isolated test tables before each DB integration test."""
    with test_db_engine.begin() as conn:
        conn.execute(
            text(
                """
                TRUNCATE TABLE
                    commute_matrix,
                    workplaces,
                    locality_amenities,
                    osm_pois,
                    locality_rent_stats,
                    listings,
                    locality_aliases,
                    localities,
                    metro_stations,
                    datasets,
                    pipeline_runs
                RESTART IDENTITY CASCADE
                """
            )
        )
    yield test_db_engine


@pytest.fixture(scope="session")
def prod_db_engine() -> Generator[Engine, None, None]:
    """Read-only verification engine pointing at loaded dev/prod PostgreSQL database."""
    engine = build_engine(get_settings().database_url)
    yield engine
    engine.dispose()
