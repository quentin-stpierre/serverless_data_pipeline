"""Searchable location index and validator matching functions/fetch_flights/location_resolver.py."""

from __future__ import annotations

from dataclasses import dataclass
import functools
import re
from typing import Literal

import airportsdata
import pycountry

LocationType = Literal["AIRPORT", "METRO", "COUNTRY"]

_IATA_CODE_RE = re.compile(r"^[A-Z]{3}$")
_ISO2_CODE_RE = re.compile(r"^[A-Z]{2}$")

KNOWN_METROS: dict[str, tuple[str, str]] = {
    "NYC": ("New York (All Airports)", "United States"),
    "LON": ("London (All Airports)", "United Kingdom"),
    "PAR": ("Paris (All Airports)", "France"),
    "TYO": ("Tokyo (All Airports)", "Japan"),
    "QBR": ("Brussels (All Airports: BRU, CRL)", "Belgium"),
    "SHA": ("Shanghai (All Airports: PVG, SHA)", "China"),
    "YMQ": ("Montreal (All Airports: YUL, YHU)", "Canada"),
    "BKK": ("Bangkok (All Airports: BKK, DMK)", "Thailand"),
    "IST": ("Istanbul (All Airports: IST, SAW)", "Turkey"),
    "DXB": ("Dubai (All Airports: DXB, DWC)", "United Arab Emirates"),
    "TPE": ("Taipei (All Airports: TPE, TSA)", "Taiwan"),
    "JKT": ("Jakarta (All Airports: CGK, HLP)", "Indonesia"),
    "QLA": ("Los Angeles (All Airports: LAX, BUR, LGB, ONT, SNA)", "United States"),
    "QMI": ("Miami (All Airports: MIA, FLL, PBI)", "United States"),
    "HOU": ("Houston (All Airports: IAH, HOU)", "United States"),
    "DTT": ("Detroit (All Airports)", "United States"),
    "BUH": ("Bucharest (All Airports: OTP, BBU)", "Romania"),
    "BHZ": ("Belo Horizonte (All Airports: CNF, PLU)", "Brazil"),
    "IEV": ("Kyiv (All Airports: KBP, IEV)", "Ukraine"),
    "CHI": ("Chicago (All Airports)", "United States"),
    "WAS": ("Washington D.C. (All Airports)", "United States"),
    "MIL": ("Milan (All Airports)", "Italy"),
    "ROM": ("Rome (All Airports)", "Italy"),
    "BER": ("Berlin (All Airports)", "Germany"),
    "MOW": ("Moscow (All Airports)", "Russia"),
    "BUE": ("Buenos Aires (All Airports)", "Argentina"),
    "SAO": ("Sao Paulo (All Airports)", "Brazil"),
    "YTO": ("Toronto (All Airports)", "Canada"),
    "RIO": ("Rio de Janeiro (All Airports)", "Brazil"),
    "SEL": ("Seoul (All Airports)", "South Korea"),
    "BJS": ("Beijing (All Airports)", "China"),
    "OSA": ("Osaka (All Airports)", "Japan"),
    "MMA": ("Malmo (All Airports)", "Sweden"),
    "SPK": ("Sapporo (All Airports)", "Japan"),
    "STO": ("Stockholm (All Airports)", "Sweden"),
}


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
