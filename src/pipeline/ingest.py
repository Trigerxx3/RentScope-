"""Dataset specifications and idempotent Kaggle public dataset downloader."""

from dataclasses import dataclass
from datetime import date
import hashlib
import io
import logging
from pathlib import Path
import zipfile

import httpx

from src.config import get_settings

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class DatasetSpec:
    """Metadata and source specification for an open rental dataset."""

    slug: str
    kaggle_ref: str
    csv_filename: str
    title: str
    source_url: str
    license: str
    snapshot_date: date


DATASET_SPECS: dict[str, DatasetSpec] = {
    "magicbricks_2024": DatasetSpec(
        slug="magicbricks_2024",
        kaggle_ref="pranayjagtap06/indian-rental-housing-price-dataset",
        csv_filename="cities_magicbricks_rental_prices.csv",
        title="Indian Rental Housing Price Dataset (MagicBricks Oct 2024 Snapshot)",
        source_url="https://www.kaggle.com/datasets/pranayjagtap06/indian-rental-housing-price-dataset",
        license="Apache 2.0",
        snapshot_date=date(2024, 10, 30),
    ),
    "makaan_2021": DatasetSpec(
        slug="makaan_2021",
        kaggle_ref="saisaathvik/house-rent-prices-of-metropolitan-cities-in-india",
        csv_filename="Bangalore_rent.csv",
        title="House Rent Prices of Metropolitan Cities in India (Makaan Jun 2021 Snapshot)",
        source_url="https://www.kaggle.com/datasets/saisaathvik/house-rent-prices-of-metropolitan-cities-in-india",
        license="CC0: Public Domain",
        snapshot_date=date(2021, 6, 1),
    ),
}


def compute_sha256(path: Path) -> str:
    """Compute hex SHA-256 digest of a file."""
    hasher = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def ensure_raw_dataset(
    spec: DatasetSpec,
    raw_root: Path | None = None,
    force_download: bool = False,
) -> Path:
    """
    Download and extract a dataset's raw CSV from Kaggle's public API if not cached locally.

    Returns the path to the extracted CSV file.
    """
    settings = get_settings()
    base_dir = (raw_root or settings.raw_data_dir) / spec.slug
    base_dir.mkdir(parents=True, exist_ok=True)
    target_csv = base_dir / spec.csv_filename

    if target_csv.exists() and target_csv.stat().st_size > 0 and not force_download:
        checksum = compute_sha256(target_csv)
        logger.info(
            "Using cached raw CSV for %s at %s (sha256=%s...)",
            spec.slug,
            target_csv,
            checksum[:12],
        )
        return target_csv

    download_url = f"https://www.kaggle.com/api/v1/datasets/download/{spec.kaggle_ref}"
    logger.info("Downloading %s from %s ...", spec.slug, download_url)

    with httpx.Client(
        follow_redirects=True,
        timeout=60.0,
        headers={"User-Agent": settings.osm_user_agent},
    ) as client:
        resp = client.get(download_url)
        resp.raise_for_status()

    with zipfile.ZipFile(io.BytesIO(resp.content)) as archive:
        if spec.csv_filename not in archive.namelist():
            raise FileNotFoundError(
                f"Expected '{spec.csv_filename}' inside {spec.kaggle_ref}, "
                f"found: {archive.namelist()}"
            )
        target_csv.write_bytes(archive.read(spec.csv_filename))

    checksum = compute_sha256(target_csv)
    logger.info(
        "Extracted %s (%d bytes, sha256=%s...)",
        target_csv.name,
        target_csv.stat().st_size,
        checksum[:12],
    )
    return target_csv
