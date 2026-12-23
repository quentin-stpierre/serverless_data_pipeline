"""Location resolution module for flight search.

Supports resolving:
- Specific 3-letter IATA airport codes (e.g. BRU, YUL, JFK)
- 3-letter IATA metropolitan area codes (e.g. NYC, LON, PAR, TYO)
- 2-letter ISO country codes (e.g. PL, GT, IT, ES, US, CA, JP, FR)
"""

from __future__ import annotations

from dataclasses import dataclass
import functools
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

# Recognized IATA metropolitan area codes that represent multi-airport cities
KNOWN_METRO_CODES: frozenset[str] = frozenset({
    "NYC",  # New York (JFK, EWR, LGA)
    "LON",  # London (LHR, LGW, STN, LTN, LCY, SEN)
    "PAR",  # Paris (CDG, ORY, BVA)
    "TYO",  # Tokyo (HND, NRT)
    "CHI",  # Chicago (ORD, MDW)
    "WAS",  # Washington DC (IAD, DCA, BWI)
    "MIL",  # Milan (MXP, LIN, BGY)
    "ROM",  # Rome (FCO, CIA)
    "BER",  # Berlin
    "MOW",  # Moscow (SVO, DME, VKO)
    "BUE",  # Buenos Aires (EZE, AEP)
    "SAO",  # Sao Paulo (GRU, CGH, VCP)
    "YTO",  # Toronto (YYZ, YTZ, YHM)
    "RIO",  # Rio de Janeiro (GIG, SDU)
    "SEL",  # Seoul (ICN, GMP)
    "BJS",  # Beijing (PEK, PKX)
    "OSA",  # Osaka (KIX, ITM)
    "MMA",  # Malmo (MMX)
    "SPK",  # Sapporo (CTS, OKD)
    "STO",  # Stockholm (ARN, BMA, NYO)
    "DTT",  # Detroit (DTW)
})

# Metro codes explicitly expanded into individual commercial airport codes for scraping
METRO_AIRPORT_EXPANSIONS: dict[str, list[str]] = {
    "QBR": ["BRU", "CRL"],
    "SHA": ["PVG", "SHA"],
    "YMQ": ["YUL", "YHU"],
    "BKK": ["BKK", "DMK"],
    "IST": ["IST", "SAW"],
    "DXB": ["DXB", "DWC"],
    "TPE": ["TPE", "TSA"],
    "JKT": ["CGK", "HLP"],
    "QLA": ["LAX", "BUR", "LGB", "ONT", "SNA"],
    "QMI": ["MIA", "FLL", "PBI"],
    "HOU": ["IAH", "HOU"],
    "BUH": ["OTP", "BBU"],
    "BHZ": ["CNF", "PLU"],
    "IEV": ["KBP", "IEV"],
}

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
