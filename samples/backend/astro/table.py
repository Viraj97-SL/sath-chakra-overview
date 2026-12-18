"""Versioned static 2027 transit table and its checksummed loader (SPEC-001 FR-18, FR-23, §8.5).

The JSON file is data, not code: the LLM interprets facts from it and never computes positions.
The SHA-256 sidecar is checked over the exact file bytes (``.gitattributes`` pins LF endings so a
Windows checkout cannot change the digest).
"""

import hashlib
import json
from datetime import date, timedelta
from functools import lru_cache
from importlib import resources
from typing import Literal, get_args

from pydantic import BaseModel, ConfigDict, ValidationError, model_validator

from sath_chakra.config import AppEnv

TABLE_FILE = "transits_2027.json"
CHECKSUM_FILE = "transits_2027.sha256"
TABLE_YEAR = 2027
YEAR_START = date(TABLE_YEAR, 1, 1)
YEAR_END = date(TABLE_YEAR, 12, 31)

Planet = Literal["saturn", "jupiter", "rahu", "ketu"]
PLANETS: tuple[str, ...] = get_args(Planet)
# The 12 zodiac signs in order, Aries first; identical to the Lagna values minus "unknown".
Sign = Literal[
    "aries", "taurus", "gemini", "cancer", "leo", "virgo", "libra", "scorpio",
    "sagittarius", "capricorn", "aquarius", "pisces",
]  # fmt: skip
SIGNS: tuple[str, ...] = get_args(Sign)


class TransitTableError(Exception):
    """The transit table is missing, tampered with, malformed or unverified."""


class TransitSegment(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    planet: Planet
    sign: Sign
    starts_on: date
    ends_on: date
    approximate: bool

    @model_validator(mode="after")
    def _within_year(self) -> "TransitSegment":
        if not (YEAR_START <= self.starts_on <= self.ends_on <= YEAR_END):
            raise ValueError("segment dates must be ordered and inside 2027")
        return self


def _start(segment: TransitSegment) -> date:
    return segment.starts_on


class TransitTable(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    version: str
    source: str
    verified_by: str | None
    zodiac: str
    segments: tuple[TransitSegment, ...]

    @model_validator(mode="after")
    def _contiguous_coverage(self) -> "TransitTable":
        for planet in PLANETS:
            expected = YEAR_START
            mine = sorted((s for s in self.segments if s.planet == planet), key=_start)
            for seg in mine:
                if seg.starts_on != expected:
                    raise ValueError(f"{planet}: gap or overlap at {expected.isoformat()}")
                expected = seg.ends_on + timedelta(days=1)
            if expected != YEAR_END + timedelta(days=1):
                raise ValueError(f"{planet}: does not cover all of 2027")
        return self


def _read(name: str) -> bytes:
    try:
        return resources.files("sath_chakra.astro").joinpath(name).read_bytes()
    except OSError as exc:
        raise TransitTableError(f"cannot read {name}") from exc


def parse_table(raw: bytes, expected_sha256: str) -> TransitTable:
    """Verify the checksum, then validate the schema. Raises ``TransitTableError``."""
    if hashlib.sha256(raw).hexdigest() != expected_sha256.strip().lower():
        raise TransitTableError("transit table checksum mismatch")
    try:
        return TransitTable.model_validate(json.loads(raw))
    except (ValueError, ValidationError) as exc:  # JSON decode errors are ValueErrors
        raise TransitTableError(f"invalid transit table: {exc}") from exc


@lru_cache(maxsize=1)
def load_table() -> TransitTable:
    """Load, verify and cache the packaged table."""
    return parse_table(_read(TABLE_FILE), _read(CHECKSUM_FILE).decode("ascii"))


def require_verified_table(app_env: AppEnv) -> None:
    """Production refuses an unverified draft table; local and staging allow it (§8.5)."""
    if app_env == "production" and load_table().verified_by is None:
        raise TransitTableError("transit table is an unverified draft; refusing in production")
