"""Searchable location index and validator matching functions/fetch_flights/location_resolver.py."""

from __future__ import annotations

import csv
from dataclasses import dataclass
import functools
from pathlib import Path
import re
from typing import Literal

import airportsdata
import pycountry

LocationType = Literal["AIRPORT", "METRO", "COUNTRY"]

_IATA_CODE_RE = re.compile(r"^[A-Z]{3}$")
_ISO2_CODE_RE = re.compile(r"^[A-Z]{2}$")

def _resolve_metro_seed_path() -> Path:
    """Locate metro_cities.csv in container (/app/seeds) or monorepo (functions/fetch_flights/seeds)."""
    candidates = [
        Path(__file__).resolve().parents[2] / "seeds" / "metro_cities.csv",
        Path(__file__).resolve().parents[3] / "functions" / "fetch_flights" / "seeds" / "metro_cities.csv",
    ]
    for path in candidates:
        if path.is_file():
            return path
    return candidates[0]


@functools.lru_cache(maxsize=1)
def load_metro_cities() -> dict[str, tuple[str, str]]:
    """Load metro city definitions from the shared metro_cities.csv seed."""
    seed_path = _resolve_metro_seed_path()
    metros: dict[str, tuple[str, str]] = {}
    if not seed_path.is_file():
        return metros
    with seed_path.open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            code = (row.get("code") or "").strip().upper()
            name = (row.get("name") or "").strip()
            country = (row.get("country") or "").strip()
            if code and name:
                metros[code] = (name, country)
    return metros


KNOWN_METROS: dict[str, tuple[str, str]] = load_metro_cities()


class LocationValidationError(ValueError):
    """Raised when an origin or destination code is invalid."""


@dataclass(frozen=True)
class LocationEntry:
    code: str
    name: str
    subtitle: str
    location_type: LocationType
    search_blob: str


@functools.lru_cache(maxsize=1)
def _load_iata_db() -> dict[str, dict]:
    return airportsdata.load("IATA")


@functools.lru_cache(maxsize=1)
def _country_name_map() -> dict[str, str]:
    mapping: dict[str, str] = {}
    for country in pycountry.countries:
        alpha2 = getattr(country, "alpha_2", None)
        name = getattr(country, "name", None)
        if alpha2 and name:
            mapping[alpha2.upper()] = name
    return mapping


@functools.lru_cache(maxsize=1)
def _countries_with_airports() -> frozenset[str]:
    db = _load_iata_db()
    countries: set[str] = set()
    for code, data in db.items():
        if not code:
            continue
        name = (data.get("name") or "").upper()
        if "AIR BASE" in name or "MILITARY" in name or "ARMY" in name:
            continue
        country_code = (data.get("country") or "").upper()
        if country_code:
            countries.add(country_code)
    return frozenset(countries)


@functools.lru_cache(maxsize=1)
def _build_location_index() -> tuple[LocationEntry, ...]:
    entries: list[LocationEntry] = []
    country_names = _country_name_map()

    # 1. Metro area codes
    for code, (label, country) in sorted(KNOWN_METROS.items()):
        entries.append(
            LocationEntry(
                code=code,
                name=label,
                subtitle=f"Metro Area · {country}",
                location_type="METRO",
                search_blob=f"{code} {label} {country}".lower(),
            )
        )

    # 2. ISO2 Countries that have commercial airports
    for country_code in sorted(_countries_with_airports()):
        country_name = country_names.get(country_code, country_code)
        entries.append(
            LocationEntry(
                code=country_code,
                name=country_name,
                subtitle=f"Country (all airports) · {country_code}",
                location_type="COUNTRY",
                search_blob=f"{country_code} {country_name}".lower(),
            )
        )

    # 3. Specific IATA airports
    db = _load_iata_db()
    for code, data in sorted(db.items()):
        if not code or len(code) != 3:
            continue
        airport_name = (data.get("name") or code).strip()
        upper_name = airport_name.upper()
        if "AIR BASE" in upper_name or "MILITARY" in upper_name or "ARMY" in upper_name:
            continue
        city = (data.get("city") or "").strip()
        country_code = (data.get("country") or "").upper()
        country_name = country_names.get(country_code, country_code)
        subtitle_parts = [p for p in (city, country_name) if p]
        subtitle = ", ".join(subtitle_parts) or country_code
        entries.append(
            LocationEntry(
                code=code.upper(),
                name=airport_name,
                subtitle=subtitle,
                location_type="AIRPORT",
                search_blob=f"{code} {city} {airport_name} {country_name} {country_code}".lower(),
            )
        )

    return tuple(entries)


def validate_location_code(raw_code: str) -> str:
    """Validate and normalize a 3-letter IATA airport/metro code or 2-letter ISO2 country code."""
    cleaned = raw_code.strip().upper()
    if _ISO2_CODE_RE.fullmatch(cleaned):
        if cleaned in _countries_with_airports():
            return cleaned
        raise LocationValidationError(
            f"No commercial airports found for 2-letter country code '{cleaned}'"
        )
    if _IATA_CODE_RE.fullmatch(cleaned):
        return cleaned
    raise LocationValidationError(
        f"Invalid location '{raw_code}'. Use a 3-letter IATA code (e.g. BRU, NYC) or 2-letter ISO country code (e.g. PL)."
    )


def search_locations(query: str, limit: int = 20) -> list[dict[str, str]]:
    """Search airports, metro areas, and countries by code, city, airport name, or country name."""
    q = query.strip().lower()
    index = _build_location_index()
    if not q:
        # Return popular hubs / metros first when query is empty
        return [
            {
                "code": e.code,
                "name": e.name,
                "subtitle": e.subtitle,
                "location_type": e.location_type,
            }
            for e in index[:limit]
        ]

    exact_code: list[LocationEntry] = []
    prefix_matches: list[LocationEntry] = []
    substring_matches: list[LocationEntry] = []

    for entry in index:
        code_lower = entry.code.lower()
        if code_lower == q:
            exact_code.append(entry)
        elif code_lower.startswith(q) or entry.name.lower().startswith(q):
            prefix_matches.append(entry)
        elif q in entry.search_blob:
            substring_matches.append(entry)

    ranked = (exact_code + prefix_matches + substring_matches)[:limit]
    return [
        {
            "code": e.code,
            "name": e.name,
            "subtitle": e.subtitle,
            "location_type": e.location_type,
        }
        for e in ranked
    ]
