"""Deterministic file-backed JSON cache for external API responses (OSM, Nominatim, ORS/OSRM)."""

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def stable_hash_key(namespace: str, payload: Any) -> str:
    """Create a deterministic SHA-256 hex digest from a namespace and JSON-serializable payload."""
    serialized = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(f"{namespace}|{serialized}".encode("utf-8")).hexdigest()


class JsonDiskCache:
    """
    Simple, atomic JSON file cache stored under `data/cache/<subdir>/`.

    Tracks runtime `cache_hits` and `cache_misses` counters so pipeline runs and
    automated tests can verify that reruns make zero external API calls.
    """

    def __init__(self, cache_dir: Path) -> None:
        self.cache_dir = cache_dir
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.cache_hits: int = 0
        self.cache_misses: int = 0

    def _path_for(self, key: str) -> Path:
        safe_name = key if key.endswith(".json") else f"{key}.json"
        return self.cache_dir / safe_name

    def get(self, key: str) -> Any | None:
        path = self._path_for(key)
        if not path.exists() or path.stat().st_size == 0:
            self.cache_misses += 1
            return None
        envelope = json.loads(path.read_text(encoding="utf-8"))
        self.cache_hits += 1
        return envelope.get("data")

    def set(self, key: str, data: Any, metadata: dict[str, Any] | None = None) -> Path:
        path = self._path_for(key)
        tmp_path = path.with_suffix(".json.tmp")
        envelope = {
            "cached_at": datetime.now(timezone.utc).isoformat(),
            "metadata": metadata or {},
            "data": data,
        }
        tmp_path.write_text(
            json.dumps(envelope, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        tmp_path.replace(path)
        return path
