"""API contract tests for the asteroid, sidereal and synastry endpoints.

The reason this file exists: an earlier change nested /numerology's
date-based numbers under a new key, which would have broken the daily worker
and the portal fixture, both of which read them at the top level. It was
caught by grepping for callers rather than by a test. These tests pin the
shapes so the next change cannot do it silently.

Handlers are called directly. starlette's TestClient needs httpx2, which is
not installed, and a contract test should not depend on it.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("ENGINE_API_KEY", "contract-test-key")

from api.main import (                                   # noqa: E402
    app, asteroids, vedic, synastry, numerology,
    NatalRequest, VedicRequest, PairRequest, NumerologyRequest,
)
from fastapi import HTTPException                        # noqa: E402

# The engine's public reference chart, and a second public chart for pairs.
REF_A = {"birth_date": "1961-08-04", "birth_time": "19:24",
         "timezone": "Pacific/Honolulu",
         "latitude": 21.3069, "longitude": -157.8583}
REF_B = {"birth_date": "1946-06-14", "birth_time": "10:30",
         "timezone": "America/New_York",
         "latitude": 40.7128, "longitude": -74.0060}


def _routes():
    return {r.path for r in app.routes}


# --------------------------------------------------------------- the routes

def test_the_new_endpoints_are_mounted():
    for path in ("/asteroids", "/vedic", "/synastry"):
        assert path in _routes(), path


def test_ashtakoota_is_not_exposed():
    """Deliberate product decision: the 36-point compatibility score reduces
    two whole charts to two Moon positions and then reports a confident
    number. It stays in the repo and out of the API. Do not wire it up
    without asking."""
    assert "/ashtakoota" not in _routes()
    assert "/compatibility" not in _routes()
    assert "src.ashtakoota" not in sys.modules


# ------------------------------------------------------- /numerology contract

def test_numerology_keeps_the_date_numbers_at_the_top_level():
    """The daily worker reads these at the top level and says so in a comment
    at src/index.js. Do not nest them."""
    r = numerology(NumerologyRequest(birth_year=1961, birth_month=8,
                                     birth_day=4))
    for key in ("life_path", "personal_year", "personal_month",
                "personal_day"):
        assert key in r, key
        assert isinstance(r[key], int), key


# ------------------------------------------------------- /asteroids contract

def test_asteroids_returns_positions_and_an_unavailable_list():
    """"unavailable" must always be present, even when empty: a caller has to
    be able to tell "not installed" from "formed no aspect"."""
    r = asteroids(NatalRequest(**REF_A))
    assert "positions" in r and "unavailable" in r
    assert isinstance(r["unavailable"], list)


def test_asteroid_positions_carry_both_poles_of_meaning():
    r = asteroids(NatalRequest(**REF_A))
    for name, body in r["positions"].items():
        for key in ("longitude", "sign", "house", "display",
                    "title", "question", "gift", "shadow"):
            assert key in body, (name, key)
        assert body["gift"] and body["shadow"], name


def test_asteroid_houses_are_in_range():
    r = asteroids(NatalRequest(**REF_A))
    for name, body in r["positions"].items():
        assert 1 <= body["house"] <= 12, name


def test_asteroid_endpoint_reports_its_orb_limit():
    """The tight orb is the point of the layer, so a consumer should be able
    to see it rather than assume planetary orbs."""
    r = asteroids(NatalRequest(**REF_A))
    assert r["max_orb"] == 3.0
    for aspect in r["aspects"]:
        assert aspect["orb"] <= r["max_orb"]


def test_big_four_are_always_present():
    r = asteroids(NatalRequest(**REF_A))
    for name in ("ceres", "pallas", "juno", "vesta"):
        assert name in r["positions"], name


# ----------------------------------------------------------- /vedic contract

def test_vedic_works_without_a_target_date():
    """Positions and nakshatras need only the birth moment. Requiring a
    target date would force a caller to invent one."""
    r = vedic(VedicRequest(**REF_A))
    assert r["dasha"]["as_of"]


def test_vedic_honours_a_target_date():
    early = vedic(VedicRequest(**{**REF_A, "target_date": "1990-01-01"}))
    late = vedic(VedicRequest(**{**REF_A, "target_date": "2026-11-25"}))
    assert early["dasha"]["maha"]["lord"] != late["dasha"]["maha"]["lord"]


def test_vedic_rejects_a_malformed_target_date_as_a_client_error():
    """A bad date is the caller's mistake and must not surface as a 500."""
    try:
        vedic(VedicRequest(**{**REF_A, "target_date": "14/06/1946"}))
    except HTTPException as exc:
        assert exc.status_code == 400
    else:
        raise AssertionError("expected an HTTPException")


def test_vedic_reports_all_three_dasha_levels():
    r = vedic(VedicRequest(**REF_A))
    for level in ("maha", "antar", "pratyantar"):
        assert r["dasha"][level] is not None, level
        assert r["dasha"][level]["lord"]


def test_vedic_reports_the_janma_nakshatra_with_its_lord():
    r = vedic(VedicRequest(**REF_A))
    janma = r["janma_nakshatra"]
    for key in ("name", "pada", "lord"):
        assert key in janma, key
    assert 1 <= janma["pada"] <= 4


def test_vedic_includes_the_ayanamsa():
    """Without it a consumer cannot tell which zodiac the numbers are in."""
    r = vedic(VedicRequest(**REF_A))
    assert 20.0 < r["ayanamsa"] < 26.0


def test_vedic_planets_carry_houses_and_nakshatras():
    r = vedic(VedicRequest(**REF_A))
    for name, body in r["planets"].items():
        for key in ("rashi", "house", "nakshatra", "pada"):
            assert key in body, (name, key)


def test_vedic_includes_both_nodes():
    r = vedic(VedicRequest(**REF_A))
    assert "rahu" in r["planets"] and "ketu" in r["planets"]


# -------------------------------------------------------- /synastry contract

def test_synastry_keeps_its_original_keys():
    """"aspects" and "composite_positions" were the whole response before the
    rewrite. They stay at the top level and keep their shapes."""
    r = synastry(PairRequest(person_a=NatalRequest(**REF_A),
                             person_b=NatalRequest(**REF_B)))
    assert isinstance(r["aspects"], list)
    assert isinstance(r["composite_positions"], dict)


def test_synastry_adds_the_new_keys_without_nesting_the_old():
    r = synastry(PairRequest(person_a=NatalRequest(**REF_A),
                             person_b=NatalRequest(**REF_B)))
    for key in ("signatures", "contacts", "angles",
                "person_a_in_person_b_houses",
                "person_b_in_person_a_houses"):
        assert key in r, key


def test_synastry_angles_report_mutual_seventh():
    r = synastry(PairRequest(person_a=NatalRequest(**REF_A),
                             person_b=NatalRequest(**REF_B)))
    angles = r["angles"]
    for key in ("a_ascendant_in_b_house", "b_ascendant_in_a_house",
                "mutual_seventh"):
        assert key in angles, key
    assert isinstance(angles["mutual_seventh"], bool)


def test_synastry_house_overlays_include_the_angles():
    """Dropping the angles from the overlay hid one person's Ascendant
    landing in the other's seventh house. It must be visible here."""
    r = synastry(PairRequest(person_a=NatalRequest(**REF_A),
                             person_b=NatalRequest(**REF_B)))
    for side in ("person_a_in_person_b_houses",
                 "person_b_in_person_a_houses"):
        for angle in ("asc", "mc", "dsc", "ic"):
            assert angle in r[side], (side, angle)


def test_synastry_signatures_are_labelled():
    r = synastry(PairRequest(person_a=NatalRequest(**REF_A),
                             person_b=NatalRequest(**REF_B)))
    for sig in r["signatures"]:
        assert sig["label"]
        for key in ("a", "b", "aspect", "orb"):
            assert key in sig, key


def test_synastry_contacts_are_sorted_tightest_first():
    r = synastry(PairRequest(person_a=NatalRequest(**REF_A),
                             person_b=NatalRequest(**REF_B)))
    orbs = [c["orb"] for c in r["contacts"]]
    assert orbs == sorted(orbs)


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    passed = failed = 0
    for t in tests:
        try:
            t()
            print(f"  PASS  {t.__name__}")
            passed += 1
        except AssertionError as e:
            print(f"  FAIL  {t.__name__}: {e}")
            failed += 1
    print(f"\n{passed}/{passed+failed} passed")
    sys.exit(0 if failed == 0 else 1)
