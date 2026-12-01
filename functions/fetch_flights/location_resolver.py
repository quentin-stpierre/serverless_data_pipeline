"""Location resolution module for flight search.

Supports resolving:
- Specific 3-letter IATA airport codes (e.g. BRU, YUL, JFK)
- 3-letter IATA metropolitan area codes (e.g. NYC, LON, PAR, TYO)
- 2-letter ISO country codes (e.g. IT, ES, US, CA, JP, FR)
- 3-letter ISO country codes (e.g. ITA, ESP, USA, CAN, JPN)
- English country names (e.g. Italy, Spain, United States, Canada, Japan)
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
})

# ISO 3166-1 alpha-2 mapping from country names and common aliases
COUNTRY_NAME_TO_ISO2: dict[str, str] = {
    # Europe
    "ALBANIA": "AL",
    "AUSTRIA": "AT",
    "BELGIUM": "BE",
    "BULGARIA": "BG",
    "CROATIA": "HR",
    "CYPRUS": "CY",
    "CZECH REPUBLIC": "CZ",
    "CZECHIA": "CZ",
    "DENMARK": "DK",
    "ESTONIA": "EE",
    "FINLAND": "FI",
    "FRANCE": "FR",
    "GERMANY": "DE",
    "DEUTSCHLAND": "DE",
    "GREECE": "GR",
    "HUNGARY": "HU",
    "ICELAND": "IS",
    "IRELAND": "IE",
    "ITALY": "IT",
    "LATVIA": "LV",
    "LITHUANIA": "LT",
    "LUXEMBOURG": "LU",
    "MALTA": "MT",
    "NETHERLANDS": "NL",
    "HOLLAND": "NL",
    "NORWAY": "NO",
    "POLAND": "PL",
    "PORTUGAL": "PT",
    "ROMANIA": "RO",
    "SLOVAKIA": "SK",
    "SLOVENIA": "SI",
    "SPAIN": "ES",
    "SWEDEN": "SE",
    "SWITZERLAND": "CH",
    "TURKEY": "TR",
    "TURKIYE": "TR",
    "UNITED KINGDOM": "GB",
    "UK": "GB",
    "GREAT BRITAIN": "GB",
    "ENGLAND": "GB",
    "SCOTLAND": "GB",
    "WALES": "GB",

    # Americas
    "CANADA": "CA",
    "UNITED STATES": "US",
    "UNITED STATES OF AMERICA": "US",
    "USA": "US",
    "MEXICO": "MX",
    "ARGENTINA": "AR",
    "BRAZIL": "BR",
    "CHILE": "CL",
    "COLOMBIA": "CO",
    "COSTA RICA": "CR",
    "DOMINICAN REPUBLIC": "DO",
    "ECUADOR": "EC",
    "GUATEMALA": "GT",
    "JAMAICA": "JM",
    "PANAMA": "PA",
    "PERU": "PE",
    "URUGUAY": "UY",

    # Asia & Oceania
    "AUSTRALIA": "AU",
    "CHINA": "CN",
    "INDIA": "IN",
    "INDONESIA": "ID",
    "JAPAN": "JP",
    "MALAYSIA": "MY",
    "NEW ZEALAND": "NZ",
    "PHILIPPINES": "PH",
    "SINGAPORE": "SG",
    "SOUTH KOREA": "KR",
    "KOREA": "KR",
    "TAIWAN": "TW",
    "THAILAND": "TH",
    "VIETNAM": "VN",
    "UNITED ARAB EMIRATES": "AE",
    "UAE": "AE",
    "QATAR": "QA",
    "ISRAEL": "IL",
    "SAUDI ARABIA": "SA",

    # Africa
    "EGYPT": "EG",
    "MOROCCO": "MA",
    "SOUTH AFRICA": "ZA",
    "KENYA": "KE",
}

# ISO 3166-1 alpha-3 mapping to alpha-2
ISO3_TO_ISO2: dict[str, str] = {
    "ALB": "AL", "AUT": "AT", "BEL": "BE", "BGR": "BG", "HRV": "HR",
    "CYP": "CY", "CZE": "CZ", "DNK": "DK", "EST": "EE", "FIN": "FI",
    "FRA": "FR", "DEU": "DE", "GRC": "GR", "HUN": "HU", "ISL": "IS",
    "IRL": "IE", "ITA": "IT", "LVA": "LV", "LTU": "LT", "LUX": "LU",
    "MLT": "MT", "NLD": "NL", "NOR": "NO", "POL": "PL", "PRT": "PT",
    "ROU": "RO", "SVK": "SK", "SVN": "SI", "ESP": "ES", "SWE": "SE",
    "CHE": "CH", "TUR": "TR", "GBR": "GB", "CAN": "CA", "USA": "US",
    "MEX": "MX", "ARG": "AR", "BRA": "BR", "CHL": "CL", "COL": "CO",
    "CRI": "CR", "DOM": "DO", "ECU": "EC", "GTM": "GT", "JAM": "JM",
    "PAN": "PA", "PER": "PE", "URY": "UY", "AUS": "AU", "CHN": "CN",
    "IND": "IN", "IDN": "ID", "JPN": "JP", "MYS": "MY", "NZL": "NZ",
    "PHL": "PH", "SGP": "SG", "KOR": "KR", "TWN": "TW", "THA": "TH",
    "VNM": "VN", "ARE": "AE", "QAT": "QA", "ISR": "IL", "SAU": "SA",
    "EGY": "EG", "MAR": "MA", "ZAF": "ZA", "KEN": "KE",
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
    - 3-letter specific airport code (e.g. 'BRU', 'YUL') -> [BRU]
    - 3-letter metro code (e.g. 'NYC', 'LON') -> [NYC]
    - 2-letter ISO country code (e.g. 'IT', 'ES') -> [all airports in country]
    - 3-letter ISO country code (e.g. 'ITA', 'ESP', 'USA') -> [all airports in country]
    - Country name (e.g. 'Italy', 'Spain') -> [all airports in country]

    Raises:
        LocationResolutionError: If input is invalid, malformed, or has 0 airports.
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

    # 1. Check if input is a recognized country name or common alias
    if upper_cleaned in COUNTRY_NAME_TO_ISO2:
        iso2 = COUNTRY_NAME_TO_ISO2[upper_cleaned]
        country_airports = get_country_airports(iso2)
        if not country_airports:
            raise LocationResolutionError(
                f"No commercial airports found for country '{cleaned}' ({iso2})"
            )
        return ResolvedLocation(
            raw_input=cleaned,
            location_type="COUNTRY",
            airports=country_airports,
            country_code=iso2,
            country_name=cleaned.title(),
        )

    # 2. Check if input is a 2-letter ISO country code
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

    # 3. Check if input is a 3-letter code
    if _IATA_CODE_RE.fullmatch(upper_cleaned):
        # 3a. Known metropolitan area codes (e.g. NYC, LON, PAR)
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

        # 3c. If not an airport code, check if it is a 3-letter ISO country code (e.g. USA, ITA, ESP)
        if upper_cleaned in ISO3_TO_ISO2:
            iso2 = ISO3_TO_ISO2[upper_cleaned]
            country_airports = get_country_airports(iso2)
            if country_airports:
                return ResolvedLocation(
                    raw_input=cleaned,
                    location_type="COUNTRY",
                    airports=country_airports,
                    country_code=iso2,
                    country_name=None,
                )

        # 3d. Fallback for valid 3-letter codes not in local static db (e.g. new or rare airports)
        return ResolvedLocation(
            raw_input=cleaned,
            location_type="AIRPORT",
            airports=[upper_cleaned],
        )

    raise LocationResolutionError(
        f"Unable to resolve '{cleaned}' as an airport code, metro code, or country"
    )
