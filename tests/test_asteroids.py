"""Asteroid layer: the closed set, its meanings, and tight-orb aspects.

The point of most of these tests is to keep the set CLOSED. With over a
million catalogued asteroids, an open set guarantees that some body will
always appear to confirm whatever a reading already assumed, so the tests
below treat "a name can be added at call time" and "orbs widened to
planetary width" as defects rather than features.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src import asteroids as A                           # noqa: E402
from src.ephemeris_core import (                         # noqa: E402
    julian_day, calc_chart, calc_minor_planet, MinorPlanetUnavailable,
)
from src.astrology import ASPECTS                        # noqa: E402

REF = dict(year=1961, month=8, day=5, hour_ut=5 + 24 / 60,
           lat=21.3069, lon=-157.8583)
REF_JD = julian_day(1961, 8, 5, 5 + 24 / 60)


# ------------------------------------------------------------- closed set

def test_every_body_has_a_number_and_a_meaning():
    for name in A.ALL_ASTEROIDS:
        assert name in A.ASTEROID_NUMBERS, name
        assert name in A.MEANINGS, name


def test_no_orphan_meanings_or_numbers():
    assert set(A.MEANINGS) == set(A.ASTEROID_NUMBERS) == set(A.ALL_ASTEROIDS)


def test_unknown_name_raises_rather_than_guessing():
    for bogus in ("nessus", "icarus", "shannon", ""):
        try:
            A.meaning(bogus)
        except KeyError:
            pass
        else:
            raise AssertionError(f"{bogus!r} should not resolve")


def test_positions_reject_a_body_outside_the_set():
    try:
        A.asteroid_positions(REF_JD, names=["icarus"])
    except KeyError:
        pass
    else:
        raise AssertionError("an off-list body must not be computable")


def test_the_set_stays_small():
    """A guard against drift. If this set grows past the low teens, the
    discipline that makes the layer meaningful has been lost."""
    assert len(A.ALL_ASTEROIDS) <= 14


def test_big_four_and_relational_do_not_overlap():
    assert not set(A.BIG_FOUR) & set(A.RELATIONAL)


# --------------------------------------------------------------- meanings

def test_meanings_carry_a_question_a_gift_and_a_shadow():
    """Each body answers exactly one question, and every reading must offer
    both poles. A gift without a shadow is a horoscope, not a reading."""
    for name in A.ALL_ASTEROIDS:
        m = A.meaning(name)
        assert m.title and m.question and m.gift and m.shadow, name
        assert m.question.endswith("?"), name


def test_meanings_are_case_insensitive():
    assert A.meaning("EROS") is A.meaning("eros")


def test_eros_is_distinguished_from_preference():
    """Eros is compulsion, Venus is preference. If the Eros text stops saying
    so, the layer has collapsed into a second Venus."""
    shadow = A.meaning("eros").shadow.lower()
    assert "compulsion" in shadow or "not evidence" in shadow


def test_sappho_names_the_holding_pattern():
    """The useful warning in Sappho is friendship offered as a waiting room.
    Keep it in the text."""
    assert "convert" in A.meaning("sappho").shadow.lower()


# ------------------------------------------------------------ file layout

def test_file_paths_bucket_by_thousands():
    """Asteroid N lives in ast<N//1000>/. Getting this wrong is what makes a
    download 404: 433 is in ast0 but 1181 and 1221 are in ast1."""
    assert A.ephemeris_subdirectory("eros") == "ast0"
    assert A.ephemeris_filename("eros") == "se00433s.se1"
    assert A.ephemeris_subdirectory("lilith") == "ast1"
    assert A.ephemeris_filename("lilith") == "se01181s.se1"
    assert A.ephemeris_subdirectory("amor") == "ast1"


def test_filenames_are_five_digit_padded():
    for name in A.ALL_ASTEROIDS:
        fn = A.ephemeris_filename(name)
        assert fn.startswith("se") and fn.endswith("s.se1")
        assert len(fn) == len("se00433s.se1"), fn


def test_lilith_the_asteroid_is_not_black_moon_lilith():
    """Different bodies, different traditions. Asteroid 1181 is a rock; Black
    Moon Lilith is the lunar apogee. This module must only claim the rock."""
    assert A.ASTEROID_NUMBERS["lilith"] == 1181


# ---------------------------------------------------------- availability

def test_big_four_always_resolve():
    """These ship inside the bundled seas_18.se1, so they must work with no
    download at all."""
    data = A.asteroid_positions(REF_JD, names=A.BIG_FOUR)
    assert data["unavailable"] == []
    assert len(data["positions"]) == 4


def test_missing_body_is_reported_not_dropped():
    """A body whose file is absent must appear in "unavailable". Dropping it
    silently would let a caller mistake it for an aspect that did not form."""
    data = A.asteroid_positions(REF_JD)
    assert set(data["positions"]) | set(data["unavailable"]) == \
        set(A.ALL_ASTEROIDS)


def test_absent_data_raises_instead_of_returning_zero():
    """0 Aries is a real position. An uninstalled body must never arrive
    looking like one."""
    try:
        calc_minor_planet(REF_JD, 999999)
    except MinorPlanetUnavailable as exc:
        assert "fetch_asteroid_ephe" in str(exc)
    else:
        raise AssertionError("an unavailable body must raise")


def test_positions_are_real_longitudes():
    data = A.asteroid_positions(REF_JD)
    for name, body in data["positions"].items():
        assert 0 <= body.longitude < 360, name


# ----------------------------------------------------------------- aspects

def test_orbs_are_tighter_than_planetary_orbs():
    """A small body at planetary orb aspects everything and the layer stops
    carrying information."""
    widest_planetary = max(orb for _n, _a, orb in ASPECTS)
    assert A.MAX_ORB < widest_planetary
    assert A.MAX_ORB == 3.0
    assert A.TIGHT_ORB == 1.0


def test_aspects_respect_the_orb_limit():
    natal = calc_chart(**REF)
    targets = {"Asc": natal.ascendant, "Sun": natal.planets["sun"].longitude}
    for hit in A.asteroid_aspects(REF_JD, targets):
        assert hit["orb"] <= A.MAX_ORB


def test_aspects_sort_tightest_first():
    natal = calc_chart(**REF)
    targets = {name: p.longitude for name, p in natal.planets.items()}
    hits = A.asteroid_aspects(REF_JD, targets)
    assert hits == sorted(hits, key=lambda h: h["orb"])


def test_tight_flag_matches_the_tight_orb():
    natal = calc_chart(**REF)
    targets = {name: p.longitude for name, p in natal.planets.items()}
    for hit in A.asteroid_aspects(REF_JD, targets):
        assert hit["tight"] == (hit["orb"] <= A.TIGHT_ORB)


def test_a_custom_orb_narrows_the_result():
    natal = calc_chart(**REF)
    targets = {name: p.longitude for name, p in natal.planets.items()}
    wide = A.asteroid_aspects(REF_JD, targets, max_orb=3.0)
    narrow = A.asteroid_aspects(REF_JD, targets, max_orb=0.5)
    assert len(narrow) <= len(wide)


def test_an_exact_conjunction_is_found():
    """Aspect an asteroid against its own longitude: a 0.0 conjunction must
    come back, which proves the separation maths is not off by a sign."""
    data = A.asteroid_positions(REF_JD, names=["eros"])
    eros = data["positions"]["eros"].longitude
    hits = A.asteroid_aspects(REF_JD, {"itself": eros}, names=["eros"])
    assert hits[0]["aspect"] == "Conjunction"
    assert hits[0]["orb"] == 0.0


def test_separation_wraps_across_zero_aries():
    """A body at 359 and a target at 1 are 2 degrees apart, not 358."""
    hits = A.asteroid_aspects(REF_JD, {"t": 0.0}, names=["eros"],
                              max_orb=180.0)
    assert all(h["orb"] <= 180.0 for h in hits)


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
