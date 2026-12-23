"""Location resolution module for flight search.

Supports resolving:
- Specific 3-letter IATA airport codes (e.g. BRU, YUL, JFK)
- 3-letter IATA metropolitan area codes (e.g. NYC, LON, PAR, TYO)
- 2-letter ISO country codes (e.g. PL, GT, IT, ES, US, CA, JP, FR)
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
import functools
from pathlib import Path
import re
from typing import Literal

try:
    import airportsdata
except ImportError:  # pragma: no cover
    airportsdata = None

LocationType = Literal["AIRPORT", "METRO", "COUNTRY"]

_INPUT_CLEAN_RE = re.compile(r"^[A-Za-z\s-]{2,64}$")
_IATA_CODE_RE = re.compile(r"^[A-Z]{3}$")
_ISO2_CODE_RE = re.compile(r"^[A-Z]{2}$")

_SEEDS_CSV_PATH = Path(__file__).resolve().parent / "seeds" / "metro_cities.csv"


@functools.lru_cache(maxsize=1)
def _load_metro_seed() -> tuple[frozenset[str], dict[str, list[str]]]:
    """Load metro city definitions from seeds/metro_cities.csv."""
    native_metros: set[str] = set()
    expansions: dict[str, list[str]] = {}
    if not _SEEDS_CSV_PATH.is_file():
        return frozenset(), {}
    with _SEEDS_CSV_PATH.open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            code = (row.get("code") or "").strip().upper()
            raw_airports = (row.get("airports") or "").strip().upper()
            if not code or not raw_airports:
                continue
            airports = [a.strip() for a in raw_airports.split("|") if a.strip()]
            if len(airports) == 1 and airports[0] == code:
                native_metros.add(code)
            else:
                expansions[code] = airports
    return frozenset(native_metros), expansions


KNOWN_METRO_CODES, METRO_AIRPORT_EXPANSIONS = _load_metro_seed()

@dataclass(frozen=True)
class ResolvedLocation:
    """Represents a resolved origin or destination search target."""

    raw_input: str
    location_type: LocationType
    airports: list[str]
    country_code: str | None = None
    country_name: str | None = None


class LocationResolutionError(ValueError):
    """Raised when an origin or destination string cannot be resolved."""


@functools.lru_cache(maxsize=1)
def _load_iata_database() -> dict[str, dict]:
    """Loads and caches the IATA airport database from airportsdata."""
    if airportsdata is None:  # pragma: no cover
        return {}
    return airportsdata.load("IATA")


def get_country_airports(country_code: str) -> list[str]:
    """Retrieves all commercial airport IATA codes for a 2-letter ISO country code."""
    db = _load_iata_database()
    target_country = country_code.upper()

    airports: list[tuple[str, str]] = []
    for code, data in db.items():
        if data.get("country") == target_country and code:
            name = (data.get("name") or "").upper()
            # Exclude known military-only / air-base only facilities if labeled as such
            if "AIR BASE" in name or "MILITARY" in name or "ARMY" in name:
                continue
            airports.append((code, data.get("city") or ""))

    # Sort deterministically
    airports.sort(key=lambda item: item[0])
    return [code for code, _ in airports]


def resolve_location(raw_input: str) -> ResolvedLocation:
    """Resolves an origin or destination input into a list of queryable IATA airport codes.

    Accepts:
    - Specific 3-letter IATA airport code (e.g. 'BRU', 'YUL') -> [BRU]
    - 3-letter IATA metro code (e.g. 'NYC', 'LON') -> [NYC]
    - 2-letter ISO country code (e.g. 'PL', 'GT', 'IT', 'ES') -> [all commercial airports in country]

    Country names (e.g. 'Poland', 'Guatemala') are rejected in favor of 2-letter country codes.

    Raises:
        LocationResolutionError: If input is invalid, malformed, a country name, or has 0 airports.
    """
    if not isinstance(raw_input, str):
        raise LocationResolutionError(
            f"Location input must be a string, got {type(raw_input).__name__}"
        )

    cleaned = raw_input.strip()
    if not cleaned or not _INPUT_CLEAN_RE.fullmatch(cleaned):
        raise LocationResolutionError(
            f"Location input '{raw_input}' contains invalid characters or length"
        )

    upper_cleaned = cleaned.upper()

    # Check if input is a 2-letter ISO country code (e.g. PL, GT, IT, ES, US)
    if _ISO2_CODE_RE.fullmatch(upper_cleaned):
        country_airports = get_country_airports(upper_cleaned)
        if country_airports:
            return ResolvedLocation(
                raw_input=cleaned,
                location_type="COUNTRY",
                airports=country_airports,
                country_code=upper_cleaned,
                country_name=None,
            )
        raise LocationResolutionError(
            f"No commercial airports found for 2-letter country code '{upper_cleaned}'"
        )

    # Check if input is a 3-letter code (airport or metro)
    if _IATA_CODE_RE.fullmatch(upper_cleaned):
        # 3a. Multi-airport metro codes expanded into individual airport queries
        if upper_cleaned in METRO_AIRPORT_EXPANSIONS:
            return ResolvedLocation(
                raw_input=cleaned,
                location_type="METRO",
                airports=list(METRO_AIRPORT_EXPANSIONS[upper_cleaned]),
            )

        # 3b. Known metropolitan area codes natively handled by Google Flights (e.g. NYC, LON, PAR)
        if upper_cleaned in KNOWN_METRO_CODES:
            return ResolvedLocation(
                raw_input=cleaned,
                location_type="METRO",
                airports=[upper_cleaned],
            )

        # 3b. If it is in the IATA database, treat it as a specific airport
        db = _load_iata_database()
        if upper_cleaned in db:
            return ResolvedLocation(
                raw_input=cleaned,
                location_type="AIRPORT",
                airports=[upper_cleaned],
            )

        # 3c. Fallback for valid 3-letter codes not in local static db (e.g. new or rare airports)
        return ResolvedLocation(
            raw_input=cleaned,
            location_type="AIRPORT",
            airports=[upper_cleaned],
        )

    raise LocationResolutionError(
        f"Country names ('{cleaned}') are not supported. Please use a 2-letter country code (e.g. 'PL', 'GT') or 3-letter airport code."
    )
