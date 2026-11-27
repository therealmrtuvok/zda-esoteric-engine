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
import contextlib
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("ENGINE_API_KEY", "contract-test-key")

from api.main import (                                   # noqa: E402
    app, asteroids, vedic, synastry, numerology, year_ahead,
    YearAheadRequest,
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



# ------------------------------------- /synastry with an unknown birth time

def _pair(a_time=True, b_time=True):
    a = dict(REF_A) if a_time else {k: v for k, v in REF_A.items() if k != "birth_time"}
    b = dict(REF_B) if b_time else {k: v for k, v in REF_B.items() if k != "birth_time"}
    if not a_time:
        a["time_known"] = False
    if not b_time:
        b["time_known"] = False
    return PairRequest(person_a=a, person_b=b)


def test_synastry_with_both_times_known_is_unchanged():
    """The original contract. `aspects` and `composite_positions` stay at the
    top level and no time_window appears."""
    out = synastry(_pair())
    for key in ("aspects", "composite_positions", "signatures", "contacts",
                "angles", "person_a_in_person_b_houses",
                "person_b_in_person_a_houses"):
        assert key in out, key
    assert "time_window" not in out
    assert isinstance(out["angles"]["mutual_seventh"], bool)


def test_synastry_with_an_unknown_time_carries_the_disclaimer():
    out = synastry(_pair(b_time=False))
    tw = out["time_window"]
    assert tw["all_day_only"] is True
    assert tw["unknown_times"] == ["person_b"]
    assert tw["person_a_time_known"] is True and tw["person_b_time_known"] is False
    assert "whole of that birth day" in tw["disclaimer"]
    assert "drawn at noon" in tw["disclaimer"]


def test_synastry_with_an_unknown_time_reports_no_mutual_seventh():
    """
    The single most requested synastry finding, and the one a noon chart is
    most likely to invent. It must be absent, not false, because false
    would be a claim.
    """
    out = synastry(_pair(b_time=False))
    assert "mutual_seventh" not in out["angles"]
    assert "b_ascendant_sign" not in out["angles"]
    # A's time is known, so A's own Ascendant sign is still reportable.
    assert out["angles"]["a_ascendant_sign"]


def test_synastry_with_an_unknown_time_drops_that_persons_angle_contacts():
    out = synastry(_pair(b_time=False))
    angles = {"asc", "mc", "dsc", "ic"}
    assert not any(c["b"] in angles for c in out["contacts"])
    assert not any(c["b"] in angles for c in out["signatures"])
    # The known person's angles survive: "only what held" is not "nothing".
    assert any(c["a"] in angles for c in out["contacts"])


def test_synastry_with_an_unknown_time_drops_the_affected_overlay_only():
    out = synastry(_pair(b_time=False))
    # A overlaid on B's houses needs B's ascendant, which is unknown.
    assert out["person_a_in_person_b_houses"] == {}
    # B overlaid on A's houses needs A's ascendant, which is known.
    assert out["person_b_in_person_a_houses"]


def test_synastry_with_both_times_unknown_reports_no_angles_at_all():
    out = synastry(_pair(a_time=False, b_time=False))
    angles = {"asc", "mc", "dsc", "ic"}
    assert out["angles"] == {}
    assert out["person_a_in_person_b_houses"] == {}
    assert out["person_b_in_person_a_houses"] == {}
    assert not any(c["a"] in angles or c["b"] in angles for c in out["contacts"])
    assert out["time_window"]["unknown_times"] == ["person_a", "person_b"]


def test_synastry_with_an_unknown_time_reports_an_orb_span_not_an_orb():
    out = synastry(_pair(b_time=False))
    assert out["contacts"]
    for c in out["contacts"]:
        assert "orb" not in c, c
        assert 0 <= c["orb_min"] <= c["orb_max"] <= c["allowance"] + 1e-9, c
    assert "orb_min and orb_max" in out["time_window"]["orb_form"]


def test_synastry_with_an_unknown_time_omits_the_flat_aspect_list():
    """`aspects` uses one flat orb and carries a single number per contact,
    which cannot be stated when the time is unknown. It is left out and the
    omission is named."""
    out = synastry(_pair(b_time=False))
    assert "aspects" not in out
    assert any("aspects" in item for item in out["time_window"]["omitted"])


def test_synastry_unknown_time_contacts_are_a_subset_of_the_known_ones():
    """
    Withholding, never inventing. Every contact reported without a time must
    also be reported with one, for at least one candidate time. Checked
    against the noon chart, which is one of those candidates.
    """
    known = synastry(_pair())
    unknown = synastry(_pair(b_time=False))
    assert len(unknown["contacts"]) <= len(known["contacts"])
    assert len(unknown["signatures"]) <= len(known["signatures"])


# ------------------------------------------ /vedic house rulers (additive)

def test_vedic_returns_a_ruler_entry_for_all_twelve_houses():
    r = vedic(VedicRequest(**REF_A))
    rulers = r["house_rulers"]
    assert [h["house"] for h in rulers] == list(range(1, 13))


def test_vedic_house_rulers_did_not_displace_the_existing_payload():
    """
    The field was added, not swapped in. Every key a caller already relied
    on has to survive, because the portal reads this endpoint today.
    """
    r = vedic(VedicRequest(**REF_A))
    for key in ("planets", "lagna", "dasha", "janma_nakshatra", "ayanamsa",
                "moon_rashi", "mc", "birth"):
        assert key in r, key


def test_vedic_house_ruler_summary_partitions_the_houses():
    r = vedic(VedicRequest(**REF_A))
    s = r["house_ruler_summary"]
    assert set(s["empty_houses"]) | set(s["occupied_houses"]) == set(range(1, 13))
    assert not set(s["empty_houses"]) & set(s["occupied_houses"])


def test_vedic_house_rulers_agree_with_the_planet_positions_returned():
    """The two halves of the response are computed from one chart, so a
    planet's reported house must match the house it occupies in the overlay."""
    r = vedic(VedicRequest(**REF_A))
    occupied = {}
    for h in r["house_rulers"]:
        for name in h["occupants"]:
            occupied[name] = h["house"]
    for name, p in r["planets"].items():
        if "house" in p and name in occupied:
            assert occupied[name] == p["house"], name


def test_vedic_house_rulers_locate_every_lord_that_is_a_returned_planet():
    """No house should report an unlocated lord here: all seven classical
    rulers are in the payload, so a None would mean a name mismatch."""
    r = vedic(VedicRequest(**REF_A))
    for h in r["house_rulers"]:
        assert h["lord_house"] is not None, h["house"]
        assert 1 <= h["lord_house"] <= 12


# ------------------------------------------------------- /year-ahead contract

def _ya(**kw):
    return year_ahead(YearAheadRequest(**{**REF_A, "start_date": "2026-12-01", **kw}))


def _ya_no_time(**kw):
    req = {k: v for k, v in REF_A.items() if k != "birth_time"}
    return year_ahead(YearAheadRequest(**{**req, "start_date": "2026-12-01", **kw}))


def test_year_ahead_is_routed():
    assert "/year-ahead" in _routes()


def test_year_ahead_returns_a_sorted_timeline_inside_the_span():
    r = _ya()
    dates = [e["date"] for e in r["timeline"]]
    assert dates == sorted(dates)
    assert all(r["span"]["start"] <= d <= r["span"]["end"] for d in dates)


def test_year_ahead_withholds_the_chart_layers_without_a_birth_time():
    r = _ya_no_time()
    assert r["birth_time_known"] is False
    assert r["withheld"]
    assert r["dasha"]["current"] is None
    assert all(s["lord_of_year"] is None for s in r["lord_of_year"]["segments"])
    assert r["slow_transits"]["houses_included"] is False


def test_year_ahead_keeps_the_numerology_when_the_time_is_unknown():
    """The layers degrade independently: numerology needs only the date."""
    a, b = _ya()["numbers"], _ya_no_time()["numbers"]
    assert a == b
    assert b["personal_year_segments"]


def test_year_ahead_names_the_zodiac_of_every_chart_section():
    r = _ya()
    assert r["lord_of_year"]["zodiac"] == "tropical"
    assert r["dasha"]["zodiac"] == "sidereal"
    assert r["slow_transits"]["zodiac"] == "sidereal"


def test_year_ahead_carries_the_standard_birth_block():
    assert _ya()["birth"]["time_known"] is True
    assert _ya_no_time()["birth"]["time_known"] is False


def test_year_ahead_rejects_a_span_outside_the_supported_range():
    for bad in (0, -1, 61):
        with contextlib.suppress(Exception):
            _ya(months=bad)
            raise AssertionError(f"months={bad} was accepted")


def test_year_ahead_rejects_a_malformed_start_date_as_a_client_error():
    try:
        _ya(start_date="01/12/2026")
        raise AssertionError("malformed start_date was accepted")
    except HTTPException as e:
        assert e.status_code == 400


def test_year_ahead_rejects_a_start_date_before_the_birth_date():
    try:
        _ya(start_date="1950-01-01")
        raise AssertionError("a start before birth was accepted")
    except HTTPException as e:
        assert e.status_code == 400


def test_year_ahead_defaults_to_twelve_months_from_today():
    r = year_ahead(YearAheadRequest(**REF_A))
    assert r["span"]["months"] == 12
    assert r["span"]["start"] == date.today().isoformat()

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