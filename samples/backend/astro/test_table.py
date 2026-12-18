"""Transit table loader and lagna-relative facts (SPEC-001 FR-18, FR-23, AC-18, AC-23).

Note: the checksum covers raw file bytes. ``.gitattributes`` pins ``eol=lf`` so a Windows
checkout (autocrlf=true) keeps the digest stable.
"""

import hashlib
import json
from importlib import resources

import pytest
from hypothesis import given
from hypothesis import strategies as st

from sath_chakra.astro.service import house_of, table_version, transit_facts
from sath_chakra.astro.table import (
    CHECKSUM_FILE,
    SIGNS,
    TABLE_FILE,
    load_table,
    parse_table,
    require_verified_table,
)
from sath_chakra.astro.table import TransitTableError as TableError

LAGNAS = list(SIGNS)


def _raw() -> bytes:
    return resources.files("sath_chakra.astro").joinpath(TABLE_FILE).read_bytes()


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _mutated(mutate: object) -> bytes:
    data = json.loads(_raw())
    mutate(data)  # type: ignore[operator]
    return json.dumps(data).encode()


def test_packaged_checksum_matches_file_bytes() -> None:
    """FR-18: the sidecar digest equals SHA-256 of the exact JSON bytes (LF endings)."""
    sidecar = resources.files("sath_chakra.astro").joinpath(CHECKSUM_FILE).read_text("ascii")
    assert b"\r" not in _raw()
    assert sidecar.strip() == _sha(_raw())


def test_load_table_is_cached_and_approved() -> None:
    """FR-18, Q-open-1: loads, caches, and carries the astrologer's approval (owner, 2026-12-17;
    the test changed with the table: it asserted the unverified draft before)."""
    table = load_table()
    assert load_table() is table
    assert table.verified_by is not None and "2026-12-17" in table.verified_by
    assert "UNVERIFIED" not in table.source
    assert table_version() == "2027.1"


def test_checksum_mismatch_raises() -> None:
    """FR-18: tampering is rejected."""
    with pytest.raises(TableError, match="checksum"):
        parse_table(_raw() + b" ", _sha(_raw()))


def test_gap_in_coverage_rejected() -> None:
    """FR-18: a gap in a planet's coverage is rejected."""

    def drop_day(data: dict[str, list[dict[str, object]]]) -> None:
        data["segments"][0]["ends_on"] = "2027-06-01"

    raw = _mutated(drop_day)
    with pytest.raises(TableError, match="gap or overlap"):
        parse_table(raw, _sha(raw))


def test_date_outside_2027_rejected() -> None:
    """FR-18: dates outside 2027 are rejected."""

    def widen(data: dict[str, list[dict[str, object]]]) -> None:
        data["segments"][0]["starts_on"] = "2026-12-31"

    raw = _mutated(widen)
    with pytest.raises(TableError, match="invalid"):
        parse_table(raw, _sha(raw))


def test_unknown_sign_rejected() -> None:
    """FR-18: sign keys must be the 12 Lagna signs."""

    def bad_sign(data: dict[str, list[dict[str, object]]]) -> None:
        data["segments"][0]["sign"] = "ophiuchus"

    raw = _mutated(bad_sign)
    with pytest.raises(TableError, match="invalid"):
        parse_table(raw, _sha(raw))


def test_malformed_json_rejected() -> None:
    """FR-18: non-JSON bytes with a matching digest still fail closed."""
    raw = b"not json"
    with pytest.raises(TableError, match="invalid"):
        parse_table(raw, _sha(raw))


def test_require_verified_table_by_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """§8.5: a draft table is refused in production only; the approved one passes everywhere."""
    for env in ("local", "staging", "production"):
        require_verified_table(env)  # type: ignore[arg-type]

    draft = load_table().model_copy(update={"verified_by": None})
    monkeypatch.setattr("sath_chakra.astro.table.load_table", lambda: draft)
    require_verified_table("local")
    require_verified_table("staging")
    with pytest.raises(TableError, match="unverified"):
        require_verified_table("production")


def test_facts_house_fixtures_aries() -> None:
    """AC-18: lagna aries, saturn in pisces is house 12 and in aries is house 1."""
    by_id = {f.id: f for f in transit_facts("aries")}
    assert by_id["saturn:pisces:2027-01-01"].house == 12
    assert by_id["saturn:aries:2027-06-03"].house == 1


def test_facts_house_fixture_cancer_rahu() -> None:
    """AC-18: lagna cancer, rahu in capricorn is house 7."""
    by_id = {f.id: f for f in transit_facts("cancer")}
    assert by_id["rahu:capricorn:2027-01-01"].house == 7
    assert by_id["ketu:cancer:2027-01-01"].house == 1


def test_fact_ids_and_deterministic_order() -> None:
    """AC-18: ids follow planet:sign:start and order is planet then date."""
    facts = transit_facts("leo")
    assert transit_facts("leo") == facts
    assert [f.id for f in facts] == [
        "saturn:pisces:2027-01-01",
        "saturn:aries:2027-06-03",
        "saturn:pisces:2027-10-20",
        "jupiter:leo:2027-01-01",
        "jupiter:cancer:2027-01-25",
        "jupiter:leo:2027-06-26",
        "rahu:capricorn:2027-01-01",
        "ketu:cancer:2027-01-01",
    ]


def test_unknown_lagna_has_no_houses() -> None:
    """AC-23: unknown lagna yields facts with no house numbers."""
    facts = transit_facts("unknown")
    assert facts
    assert all(f.house is None for f in facts)


@given(lagna=st.sampled_from(LAGNAS), sign=st.sampled_from(LAGNAS))
def test_house_in_range_and_own_sign_is_first(lagna: str, sign: str) -> None:
    """AC-18: houses are 1..12 and the lagna sign itself is house 1."""
    assert 1 <= house_of(sign, lagna) <= 12
    assert house_of(lagna, lagna) == 1
