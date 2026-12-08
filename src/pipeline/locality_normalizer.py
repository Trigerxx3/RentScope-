"""Deterministic Bengaluru locality-name normalizer and slugifier."""

import json
import re
from dataclasses import dataclass
from pathlib import Path

from src.config import get_settings


@dataclass(frozen=True)
class NormalizedLocality:
    """Canonical representation of a cleaned Bengaluru locality."""

    name: str
    slug: str
    zone: str | None
    raw_key: str


def slugify_locality(name: str) -> str:
    """Convert canonical locality name into a URL-safe slug."""
    cleaned = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return cleaned


class LocalityNormalizer:
    """Maps messy broker locality strings to canonical Bengaluru neighborhoods."""

    # Prefix/suffix sector, stage, phase, block tokens to strip when normalizing
    _STAGE_PHASE_PATTERNS = [
        # e.g. "Sector 2 HSR Layout", "Phase 7 JP Nagar", "Block 6th Koramangala", "1A Block Koramangala"
        re.compile(
            r"^(?:sector|phase|stage|block)\s+[0-9a-z]+(?:st|nd|rd|th)?\s+",
            re.IGNORECASE,
        ),
        re.compile(
            r"^[0-9]+[a-z]?(?:st|nd|rd|th)?\s+(?:sector|phase|stage|block)\s+",
            re.IGNORECASE,
        ),
        # e.g. "HSR Layout Sector 2", "BTM Layout 2nd Stage", "JP Nagar Phase 7", "Electronic City Phase II"
        re.compile(
            r"\s+(?:sector|phase|stage|block)\s+(?:[0-9a-z]+(?:st|nd|rd|th)?|[ivx]+)$",
            re.IGNORECASE,
        ),
        re.compile(
            r"\s+[0-9]+[a-z]?(?:st|nd|rd|th)?\s+(?:sector|phase|stage|block)$",
            re.IGNORECASE,
        ),
    ]

    _ACRONYM_FIXES = {
        "Hsr Layout": "HSR Layout",
        "Btm Layout": "BTM Layout",
        "Jp Nagar": "JP Nagar",
        "Kr Puram": "KR Puram",
        "Cv Raman Nagar": "CV Raman Nagar",
        "Rr Nagar": "RR Nagar",
        "Rt Nagar": "RT Nagar",
        "Hbr Layout": "HBR Layout",
        "Hrbr Layout": "HRBR Layout",
        "Beml Layout": "BEML Layout",
        "Aecs Layout": "AECS Layout",
        "Hal Layout": "HAL Layout",
        "Ombr Layout": "OMBR Layout",
        "Hsbc Layout": "HSBC Layout",
        "Itpl": "ITPL",
        "Mg Road": "MG Road",
        "Rmz": "RMZ",
        "Rmv": "RMV",
        "Rmv 2Nd Stage": "RMV 2nd Stage",
        "Hmt Layout": "HMT Layout",
        "Bda Layout": "BDA Layout",
        "Nri Layout": "NRI Layout",
        "Bhel Layout": "BHEL Layout",
    }

    def __init__(self, reference_path: Path | None = None) -> None:
        path = reference_path or (get_settings().reference_dir / "locality_aliases.json")
        payload = json.loads(path.read_text(encoding="utf-8"))
        self.aliases: dict[str, str] = {
            self._basic_clean(k): v for k, v in payload.get("aliases", {}).items()
        }
        self.zones: dict[str, str] = payload.get("zones", {})
        self.invalid_regexes = [
            re.compile(pat, re.IGNORECASE) for pat in payload.get("invalid_patterns", [])
        ]
        # Build sorted canonical names (longest first) for parent-locality extraction from house_type
        canonical_set = set(self.aliases.values()) | set(self.zones.keys())
        self._known_canonicals: list[tuple[str, str]] = sorted(
            [(c.lower(), c) for c in canonical_set],
            key=lambda item: len(item[0]),
            reverse=True,
        )

    @staticmethod
    def _basic_clean(value: str) -> str:
        """Lowercase, strip city suffixes, collapse punctuation and whitespace."""
        text = value.strip().lower()
        # Take primary locality if comma-separated with Airport Road / Bangalore etc.
        text = re.sub(r"[,\-/]+", " ", text)
        text = re.sub(r"\b(?:bangalore|bengaluru|karnataka|india)\b", " ", text)
        text = re.sub(r"\b(?:east|west|north|south)\s*$", lambda m: m.group(0), text)
        text = re.sub(r"[().'\"]+", "", text)
        text = re.sub(r"\s+", " ", text).strip()
        return text

    def _strip_subarea_modifiers(self, key: str) -> str:
        """Iteratively remove Stage/Phase/Sector/Block prefixes or suffixes."""
        current = key
        for _ in range(2):
            for pat in self._STAGE_PHASE_PATTERNS:
                updated = pat.sub("", current).strip()
                if updated and len(updated) >= 3:
                    current = updated
        return current

    def _title_case_clean(self, raw_clean: str) -> str:
        titled = " ".join(word.capitalize() for word in raw_clean.split())
        for bad, good in self._ACRONYM_FIXES.items():
            if titled == bad:
                return good
            if titled.startswith(bad + " "):
                titled = good + titled[len(bad) :]
        return titled

    def normalize(
        self, raw_locality: str | None, fallback_context: str | None = None
    ) -> NormalizedLocality | None:
        """
        Normalize a raw locality string into a canonical Bengaluru locality.

        Returns None if the string is missing, invalid, a highway code, or non-locality noise.
        """
        if not raw_locality or not raw_locality.strip():
            return None

        raw_key = self._basic_clean(raw_locality)
        if not raw_key or len(raw_key) < 3 or len(raw_key) > 65:
            return None

        for inv in self.invalid_regexes:
            if inv.search(raw_key):
                return None

        # 1. Exact alias hit on cleaned raw string
        if raw_key in self.aliases:
            canonical = self.aliases[raw_key]
            return NormalizedLocality(
                name=canonical,
                slug=slugify_locality(canonical),
                zone=self.zones.get(canonical),
                raw_key=raw_key,
            )

        # 2. Strip Sector / Stage / Phase / Block tokens and re-check aliases
        stripped = self._strip_subarea_modifiers(raw_key)
        if stripped in self.aliases:
            canonical = self.aliases[stripped]
            return NormalizedLocality(
                name=canonical,
                slug=slugify_locality(canonical),
                zone=self.zones.get(canonical),
                raw_key=raw_key,
            )

        # 3. Check if stripped directly matches a known canonical neighborhood
        for known_low, known_canon in self._known_canonicals:
            if stripped == known_low:
                return NormalizedLocality(
                    name=known_canon,
                    slug=slugify_locality(known_canon),
                    zone=self.zones.get(known_canon),
                    raw_key=raw_key,
                )

        # 4. If fallback_context (e.g., MagicBricks `house_type` title) mentions a known canonical
        if fallback_context:
            ctx_clean = self._basic_clean(fallback_context)
            for known_low, known_canon in self._known_canonicals:
                if re.search(rf"\b{re.escape(known_low)}\b", ctx_clean):
                    return NormalizedLocality(
                        name=known_canon,
                        slug=slugify_locality(known_canon),
                        zone=self.zones.get(known_canon),
                        raw_key=raw_key,
                    )
            for alias_key, alias_canon in self.aliases.items():
                if len(alias_key) >= 5 and re.search(rf"\b{re.escape(alias_key)}\b", ctx_clean):
                    return NormalizedLocality(
                        name=alias_canon,
                        slug=slugify_locality(alias_canon),
                        zone=self.zones.get(alias_canon),
                        raw_key=raw_key,
                    )

        # 5. Otherwise retain clean title-cased neighborhood name (for genuine tail localities)
        canonical = self._title_case_clean(stripped)
        return NormalizedLocality(
            name=canonical,
            slug=slugify_locality(canonical),
            zone=self.zones.get(canonical),
            raw_key=raw_key,
        )
