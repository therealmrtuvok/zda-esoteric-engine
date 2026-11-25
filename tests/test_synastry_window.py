"""
Comparing two charts when a birth time is unknown.

The rule these tests pin: show only what held for the whole birth day, and
report everything else as absent rather than as probable. A noon chart is
not a weaker version of the real chart, it is a different person's chart,
and the findings it fabricates are the ones a reader most wants to believe
(whose seventh house you sit in, Venus on the Descendant).

The interesting property is that nothing here is special-cased by body. The
angles vanish because they cover all 360 degrees in a day, the Moon survives
or not depending on whether its thirteen degrees of travel fit inside the
orb, and the Sun and planets survive because they barely move. One rule,
applied to intervals.

Also pinned here: three defects in the signature table, all found by
auditing it rather than by a failing reading.
  1. "Venus on the Descendant" existed in one direction only, so B's Venus
     on A's Descendant returned no signatures while the mirror returned it.
  2. The same fact was listed twice, as a Descendant conjunction and as an
     Ascendant opposition, so every axis signature appeared doubled.
  3. mutual_seventh indexed SIGNS without normalising, so an ascendant of
     exactly 360.0 raised IndexError.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.synastry import (                               # noqa: E402
    PARTNERSHIP_SIGNATURES, _SIGNATURE_LOOKUP, contacts, mutual_seventh,
    signatures, stable_contacts, stable_house_overlay,
    _ang_dist, _arc_contains, _interval_within, _orb_span,
)
from src.time_window import (                            # noqa: E402
    ANGLE_POINTS, FULL_TURN, fixed_point_ranges, midpoint_ranges,
    point_ranges, stable_signs,
)
from src.ephemeris_core import calc_chart, julian_day    # noqa: E402

ANGLES_SET = set(ANGLE_POINTS)

# A day with no birth time, at Greenwich. Reference data, not anyone's chart.
JD_START = julian_day(1970, 3, 15, 0.0)
JD_END = julian_day(1970, 3, 16, 0.0) - 1 / 1440
LAT, LON = 51.4779, -0.0015


# ── the interval primitives ────────────────────────────────────────────

def test_zero_width_interval_is_just_a_point():
    assert _interval_within(10.0, 10.0, 10.0, 0.0)
    assert not _interval_within(10.0, 10.0, 15.0, 4.0)
    assert _interval_within(10.0, 10.0, 15.0, 5.0)


def test_interval_must_fit_entirely_inside_the_orb():
    """Half in orb is not in orb. This is the whole point of the layer."""
    assert _interval_within(0.0, 4.0, 0.0, 4.0)
    assert not _interval_within(0.0, 5.0, 0.0, 4.0)


def test_interval_sweeping_the_opposite_point_can_never_be_tight():
    """
    Distance to a centre peaks at 180 at the point opposite it, so an
    interval passing through there reaches 180 however narrow it looks.
    """
    assert not _interval_within(170.0, 190.0, 0.0, 90.0)
    assert _interval_within(170.0, 190.0, 0.0, 180.0)


def test_a_full_turn_holds_nothing():
    """The angles rely on this: 360 degrees of travel cannot stay in orb."""
    assert not _interval_within(*FULL_TURN, 0.0, 179.0)
    assert not _interval_within(0.0, 400.0, 90.0, 20.0)


def test_arc_contains_wraps_past_zero_aries():
    assert _arc_contains(355.0, 368.0, 2.0)
    assert _arc_contains(355.0, 368.0, 358.0)
    assert not _arc_contains(355.0, 368.0, 100.0)


def test_orb_span_is_zero_when_exactness_is_inside_the_interval():
    tight, wide = _orb_span(-2.0, 3.0, 0.0)
    assert tight == 0.0
    assert wide == 3.0


def test_orb_span_uses_the_near_end_when_exactness_is_outside():
    tight, wide = _orb_span(4.0, 7.0, 0.0)
    assert tight == 4.0 and wide == 7.0


def test_ang_dist_never_exceeds_180():
    for a, b in ((0, 359), (10, 350), (0, 180), (90, 271)):
        assert 0 <= _ang_dist(float(a), float(b)) <= 180


# ── stable_contacts against the exact-time path ────────────────────────

def test_zero_width_ranges_reproduce_the_exact_time_contacts():
    """
    The all-day layer must agree with the exact layer when nothing moves.
    Without this the two paths could drift and a known-time chart would
    quietly get different answers from an unknown-time one.
    """
    a = {"sun": 10.0, "moon": 100.0, "venus": 200.0, "asc": 300.0}
    b = {"sun": 190.0, "moon": 103.0, "venus": 40.0, "asc": 120.0}
    exact = sorted((c.a, c.b, c.aspect) for c in contacts(a, b))
    stable = sorted((c["a"], c["b"], c["aspect"])
                    for c in stable_contacts({k: (v, v) for k, v in a.items()},
                                             {k: (v, v) for k, v in b.items()}))
    assert exact == stable, f"{exact} != {stable}"


def test_zero_width_orb_min_equals_orb_max():
    out = stable_contacts({"sun": (10.0, 10.0)}, {"moon": (13.0, 13.0)})
    assert len(out) == 1
    assert out[0]["orb_min"] == out[0]["orb_max"] == 3.0


# ── the Moon: survives or not, decided per contact ─────────────────────

def test_a_moon_arc_inside_the_orb_survives():
    """
    13 degrees of Moon travel centred on an 8 degree conjunction orb: the
    whole arc stays within 8 degrees of exact, so the contact holds all day.
    """
    out = stable_contacts({"sun": (100.0, 100.0)}, {"moon": (94.0, 106.0)})
    assert [c["aspect"] for c in out] == ["Conjunction"]
    assert out[0]["orb_min"] == 0.0
    assert out[0]["orb_max"] == 6.0


def test_a_moon_arc_that_leaves_the_orb_is_dropped_entirely():
    """
    Not reported with a wide orb, not reported as uncertain. Absent. For
    part of the day there was no conjunction at all.
    """
    out = stable_contacts({"sun": (100.0, 100.0)}, {"moon": (95.0, 115.0)})
    assert out == [], out


def test_the_moon_is_not_special_cased():
    """Same arc, same verdict, whatever the body is called."""
    moon = stable_contacts({"sun": (100.0, 100.0)}, {"moon": (95.0, 115.0)})
    mars = stable_contacts({"sun": (100.0, 100.0)}, {"mars": (95.0, 115.0)})
    assert moon == mars == []


# ── the angles fall out on their own ───────────────────────────────────

def test_an_unknown_charts_angles_make_no_contacts():
    ranges_b = {name: FULL_TURN for name in ANGLE_POINTS}
    ranges_b["sun"] = (10.0, 11.0)
    out = stable_contacts({"sun": (10.5, 10.5)}, ranges_b)
    assert all(c["b"] not in ANGLES_SET for c in out), out
    assert any(c["b"] == "sun" for c in out)


def test_a_known_charts_angles_still_make_contacts():
    """
    "Only what held all day" is not "nothing about angles". If A's time is
    known, A's Ascendant is exact and can contact B's slow planets.
    """
    out = stable_contacts({"asc": (100.0, 100.0)}, {"saturn": (101.0, 101.2)})
    assert [c["a"] for c in out] == ["asc"]


def test_both_times_unknown_leaves_no_angle_anywhere():
    full = {name: FULL_TURN for name in ANGLE_POINTS}
    out = stable_contacts({**full, "sun": (1.0, 2.0)},
                          {**full, "sun": (1.0, 2.0)})
    assert not any(c["a"] in ANGLES_SET or c["b"] in ANGLES_SET for c in out)


# ── house overlays ─────────────────────────────────────────────────────

def test_no_overlay_survives_an_unknown_ascendant():
    out = stable_house_overlay({"sun": (10.0, 10.0), "mars": (50.0, 50.0)}, FULL_TURN)
    assert out == {}


def test_overlay_survives_a_known_ascendant_and_a_contained_point():
    out = stable_house_overlay({"sun": (95.0, 100.0)}, (0.0, 0.0))
    assert out == {"sun": 4}


def test_a_point_straddling_a_house_cusp_is_omitted_not_rounded():
    """
    Sixth and seventh are not a near miss of each other, so a point that
    could be in either is left out rather than given the one it holds at
    noon.
    """
    out = stable_house_overlay({"sun": (28.0, 32.0)}, (0.0, 0.0))
    assert out == {}


def test_an_exact_point_lands_in_exactly_one_house():
    for lon, house in ((0.0, 1), (29.9, 1), (30.1, 2), (359.9, 12)):
        assert stable_house_overlay({"x": (lon, lon)}, (0.0, 0.0)) == {"x": house}


def test_overlay_wrapping_past_zero_aries_is_not_double_counted():
    """An interval from 355 to 365 spans two houses and must be dropped."""
    assert stable_house_overlay({"x": (355.0, 365.0)}, (0.0, 0.0)) == {}


# ── real ephemeris ranges ──────────────────────────────────────────────

def test_a_real_birth_day_gives_the_angles_a_full_turn():
    r = point_ranges(JD_START, JD_END, LAT, LON)
    for name in ANGLE_POINTS:
        assert r[name] == FULL_TURN, name


def test_the_moon_moves_about_thirteen_degrees_in_a_day():
    lo, hi = point_ranges(JD_START, JD_END, LAT, LON)["moon"]
    assert 11.0 < hi - lo < 15.5, hi - lo


def test_the_slow_planets_barely_move():
    r = point_ranges(JD_START, JD_END, LAT, LON)
    for name in ("saturn", "jupiter", "uranus", "neptune", "pluto"):
        lo, hi = r[name]
        assert hi - lo < 0.3, (name, hi - lo)


def test_a_known_chart_has_zero_width_ranges():
    chart = calc_chart(1970, 3, 15, 4.0, LAT, LON)
    for name, (lo, hi) in fixed_point_ranges(chart).items():
        assert lo == hi, name


def test_stable_signs_drops_a_body_that_changed_sign():
    r = point_ranges(JD_START, JD_END, LAT, LON)
    stable = stable_signs(r)
    # The Moon crosses from Cancer into Leo on this day.
    assert "moon" not in stable
    assert "saturn" in stable and stable["saturn"]["exact"] is False


def test_stable_signs_marks_an_exact_position_exact():
    assert stable_signs({"sun": (10.0, 10.0)})["sun"]["exact"] is True


def test_composite_midpoints_exclude_the_angles():
    a = point_ranges(JD_START, JD_END, LAT, LON)
    b = fixed_point_ranges(calc_chart(1961, 8, 4, 5.4, 21.3069, -157.8583))
    mids = midpoint_ranges(a, b)
    assert not (set(mids) & ANGLES_SET)
    assert "sun" in mids


def test_a_composite_midpoint_is_half_as_uncertain_as_its_widest_parent():
    mids = midpoint_ranges({"moon": (0.0, 12.0)}, {"moon": (100.0, 100.0)})
    lo, hi = mids["moon"]
    assert abs((hi - lo) - 6.0) < 0.01, hi - lo


# ── the signature table defects ────────────────────────────────────────

def test_venus_on_the_descendant_is_found_in_both_directions():
    """
    Before the fix, B's Venus on A's Descendant returned no signatures at
    all while A's Venus on B's Descendant returned it. The same class of
    defect as overlaying only planets and missing the mutual seventh.
    """
    a = {"asc": 10.0, "dsc": 190.0, "venus": 45.0}
    b = {"asc": 100.0, "dsc": 280.0, "venus": 190.0}
    found = [s.signature for s in signatures(a, b)]
    assert "Venus on the Descendant" in found, found


def test_every_signature_between_two_different_bodies_has_its_mirror():
    missing = [(a, asp, b) for a, asp, b, _ in PARTNERSHIP_SIGNATURES
               if a != b and (b, asp, a) not in _SIGNATURE_LOOKUP]
    assert not missing, f"one-directional signatures: {missing}"


def test_no_signature_is_the_same_fact_stated_through_the_opposite_point():
    """
    dsc is always asc + 180, so "Venus conjunct the Descendant" and "Venus
    opposite the Ascendant" are one fact with one orb. Listing both made
    every axis signature appear twice in a reading.
    """
    opposite = {"asc": "dsc", "dsc": "asc", "mc": "ic", "ic": "mc"}
    flip = {"Conjunction": "Opposition", "Opposition": "Conjunction"}
    dupes = []
    for a, asp, b, _ in PARTNERSHIP_SIGNATURES:
        if b in opposite and asp in flip:
            restated = (a, flip[asp], opposite[b])
            if restated in _SIGNATURE_LOOKUP:
                dupes.append(((a, asp, b), restated))
        if a in opposite and asp in flip:
            restated = (opposite[a], flip[asp], b)
            if restated in _SIGNATURE_LOOKUP:
                dupes.append(((a, asp, b), restated))
    assert not dupes, f"same fact listed twice: {dupes}"


def test_an_axis_signature_is_reported_once_per_real_occurrence():
    a = {"asc": 10.0, "dsc": 190.0, "venus": 280.0}
    b = {"asc": 100.0, "dsc": 280.0, "venus": 5.0}
    labels = [s.signature for s in signatures(a, b)]
    assert labels.count("Venus on the Descendant") == 1, labels


def test_juno_signatures_are_found_in_both_directions():
    a = {"sun": 50.0, "juno": 200.0}
    b = {"sun": 200.0, "juno": 50.0}
    found = [(s.a, s.b, s.signature) for s in signatures(a, b)]
    assert ("juno", "sun", "Juno on the Sun") in found, found
    assert ("sun", "juno", "Juno on the Sun") in found, found


def test_mutual_seventh_handles_an_ascendant_at_exactly_360():
    """Raised IndexError before the fix."""
    class C:
        def __init__(self, asc, mc):
            self.ascendant, self.mc = asc, mc

    assert mutual_seventh(C(360.0, 90.0), C(10.0, 100.0))["a_ascendant_sign"] == "Aries"


def test_mutual_seventh_handles_a_slightly_negative_ascendant():
    """
    Worse than the crash: a negative index returned Pisces, a wrong sign
    that looks like an answer.
    """
    class C:
        def __init__(self, asc, mc):
            self.ascendant, self.mc = asc, mc

    assert mutual_seventh(C(-0.5, 90.0), C(10.0, 100.0))["a_ascendant_sign"] == "Pisces"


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
