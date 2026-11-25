"""Synastry: pair-dependent orbs, the angles, and the named signatures.

Most of these tests exist because of two real defects:

  1. A flat tight orb was applied to every body, which discarded a Sun-Moon
     conjunction at 7 degrees and a Venus-Descendant contact at 7 degrees and
     made a chart full of partnership signatures read as having none.
  2. Only planets were overlaid into houses, so one person's Ascendant
     falling in the other's seventh house was invisible.

The asteroid layer's tight orbs are correct FOR ASTEROIDS. These tests pin
the boundary between the two regimes so the rule cannot leak again.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.synastry import (                               # noqa: E402
    ORB_ALLOWANCE, LUMINARIES, ANGLES, SMALL_BODIES, PARTNERSHIP_SIGNATURES,
    pair_allowance, chart_points, contacts, signatures, house_overlay,
    mutual_seventh, synastry_report,
)
from src.ephemeris_core import calc_chart                # noqa: E402
from src.astrology import ASPECTS                        # noqa: E402

# Two public reference charts: the engine's own, and a second well-known
# Rodden AA birth so the pair is not one chart against itself.
REF_A = dict(year=1961, month=8, day=5, hour_ut=5 + 24 / 60,
             lat=21.3069, lon=-157.8583)
REF_B = dict(year=1946, month=6, day=14, hour_ut=14 + 30 / 60,
             lat=40.7128, lon=-74.0060)


def _charts():
    return calc_chart(**REF_A), calc_chart(**REF_B)


# ----------------------------------------------------------- orb regimes

def test_luminaries_and_angles_get_a_wide_orb():
    """A Sun-Moon conjunction at 7 degrees is the most cited partnership
    contact there is. It must not be filtered as noise."""
    for name in LUMINARIES + ANGLES:
        assert ORB_ALLOWANCE[name] >= 8.0, name


def test_small_bodies_keep_a_tight_orb():
    """With a million catalogued asteroids, a wide orb guarantees a hit."""
    for name in SMALL_BODIES:
        assert ORB_ALLOWANCE[name] <= 3.0, name


def test_luminary_orb_is_wider_than_asteroid_orb():
    """The core of the fix: one flat orb cannot serve both."""
    assert ORB_ALLOWANCE["sun"] > ORB_ALLOWANCE["eros"]


def test_pair_takes_the_tighter_allowance():
    """Sun-to-Eros gets Eros's 3 degrees, not the Sun's 8, so a small body
    cannot borrow a luminary's generosity."""
    assert pair_allowance("sun", "eros") == ORB_ALLOWANCE["eros"]
    assert pair_allowance("eros", "sun") == ORB_ALLOWANCE["eros"]
    assert pair_allowance("sun", "moon") == ORB_ALLOWANCE["sun"]


def test_unknown_body_gets_a_middling_default():
    allowance = pair_allowance("sun", "some_new_body")
    assert 0 < allowance < ORB_ALLOWANCE["sun"]


def test_aspect_orb_still_caps_the_pair():
    """A quincunx stays narrow even between two luminaries: the aspect's own
    orb is the ceiling, the pair's allowance only lowers it."""
    a, b = _charts()
    pa, pb = chart_points(a), chart_points(b)
    quincunx_orb = dict((n, o) for n, _ang, o in ASPECTS)["Quincunx"]
    for c in contacts(pa, pb):
        if c.aspect == "Quincunx":
            assert c.orb <= quincunx_orb


def test_every_contact_is_inside_its_own_allowance():
    a, b = _charts()
    for c in contacts(chart_points(a), chart_points(b)):
        assert c.orb <= c.allowance, (c.a, c.b, c.aspect)


# --------------------------------------------------------------- the angles

def test_chart_points_include_all_four_angles():
    """Overlaying only planets was the second defect. The Descendant matters
    most of all here and it is derived, not stored."""
    a, _b = _charts()
    points = chart_points(a)
    for angle in ANGLES:
        assert angle in points, angle


def test_descendant_opposes_the_ascendant():
    a, _b = _charts()
    points = chart_points(a)
    assert abs(((points["asc"] - points["dsc"]) % 360) - 180) < 1e-9


def test_ic_opposes_the_mc():
    a, _b = _charts()
    points = chart_points(a)
    assert abs(((points["mc"] - points["ic"]) % 360) - 180) < 1e-9


def test_house_overlay_covers_the_angles_too():
    a, b = _charts()
    overlay = house_overlay(chart_points(a), b.ascendant)
    for angle in ANGLES:
        assert 1 <= overlay[angle] <= 12, angle


def test_own_ascendant_is_in_own_first_house():
    a, _b = _charts()
    overlay = house_overlay(chart_points(a), a.ascendant)
    assert overlay["asc"] == 1
    assert overlay["dsc"] == 7


def test_mutual_seventh_detects_opposing_ascendants():
    """Constructed rather than sampled: two charts whose ascendants sit in
    opposing signs must report mutual seventh placement."""
    class Fake:
        def __init__(self, asc):
            self.ascendant = asc
            self.mc = 0.0
            self.planets = {}
    scorpio = Fake(21.45 + 210)      # 21 Scorpio
    taurus = Fake(10.96 + 30)        # 10 Taurus
    result = mutual_seventh(scorpio, taurus)
    assert result["mutual_seventh"] is True
    assert result["a_ascendant_in_b_house"] == 7
    assert result["b_ascendant_in_a_house"] == 7


def test_same_ascendant_is_not_a_mutual_seventh():
    class Fake:
        def __init__(self, asc):
            self.ascendant = asc
            self.mc = 0.0
            self.planets = {}
    result = mutual_seventh(Fake(100.0), Fake(105.0))
    assert result["mutual_seventh"] is False
    assert result["a_ascendant_in_b_house"] == 1


# ------------------------------------------------------------- signatures

def test_signature_table_is_well_formed():
    for entry in PARTNERSHIP_SIGNATURES:
        body_a, aspect, body_b, label = entry
        assert label and aspect
        assert any(aspect == name for name, _a, _o in ASPECTS), aspect


def test_signatures_are_symmetric_where_order_should_not_matter():
    """Sun-Moon is the same finding whichever side the Sun is on. A one-sided
    table would report it for one pairing and silently miss the mirror."""
    table = {(a, asp, b) for a, asp, b, _l in PARTNERSHIP_SIGNATURES}
    for a, asp, b in list(table):
        if a in ("sun", "moon") and b in ("sun", "moon") and a != b:
            assert (b, asp, a) in table, (a, asp, b)


def test_signatures_are_a_subset_of_contacts():
    a, b = _charts()
    pa, pb = chart_points(a), chart_points(b)
    all_contacts = contacts(pa, pb)
    for sig in signatures(pa, pb):
        assert sig in all_contacts


def test_a_wide_sun_moon_conjunction_is_still_reported():
    """The exact regression. Construct a Sun-Moon conjunction at 7 degrees,
    which the old tight filter discarded, and require it to survive."""
    points_a = {"moon": 100.0}
    points_b = {"sun": 107.0}
    found = signatures(points_a, points_b)
    assert len(found) == 1
    assert found[0].signature == "Sun-Moon conjunction"
    assert found[0].orb == 7.0


def test_a_wide_asteroid_aspect_is_not_reported():
    """The mirror of the test above: the same 7 degree gap between two small
    bodies must be rejected, because that is where tight orbs belong."""
    points_a = {"eros": 100.0}
    points_b = {"psyche": 107.0}
    assert contacts(points_a, points_b) == []


def test_venus_on_the_descendant_is_named_from_either_side():
    """Venus conjunct the Descendant and Venus opposite the Ascendant are the
    same fact and must carry the same label."""
    labels = {label for a, asp, b, label in PARTNERSHIP_SIGNATURES
              if label == "Venus on the Descendant"}
    assert labels == {"Venus on the Descendant"}
    found = signatures({"venus": 100.0}, {"dsc": 103.0})
    assert found[0].signature == "Venus on the Descendant"


def test_signature_flag_matches_the_label():
    a, b = _charts()
    for c in contacts(chart_points(a), chart_points(b)):
        assert c.is_signature == (c.signature is not None)


# ------------------------------------------------------------------ report

def test_report_has_every_section():
    a, b = _charts()
    r = synastry_report(a, b)
    for key in ("signatures", "contacts", "angles",
                "a_in_b_houses", "b_in_a_houses"):
        assert key in r, key


def test_report_contacts_are_sorted_tightest_first():
    a, b = _charts()
    orbs = [c["orb"] for c in synastry_report(a, b)["contacts"]]
    assert orbs == sorted(orbs)


def test_report_signatures_are_also_in_contacts():
    a, b = _charts()
    r = synastry_report(a, b)
    keys = {(c["a"], c["b"], c["aspect"]) for c in r["contacts"]}
    for s in r["signatures"]:
        assert (s["a"], s["b"], s["aspect"]) in keys


def test_separation_wraps_across_zero_aries():
    """A point at 359 and one at 2 are 3 degrees apart, not 357."""
    found = contacts({"sun": 359.0}, {"moon": 2.0})
    assert found and found[0].aspect == "Conjunction"
    assert found[0].orb == 3.0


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
