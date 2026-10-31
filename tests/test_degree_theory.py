"""Acceptance tests for the degree theory layer."""

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from src.degree_theory import (
    degree_number, degree_sign, degree_pass, degree_profile, TRADITIONAL_RULERS,
)
from src.astrology import SIGNS


def test_three_passes_through_the_zodiac():
    # Libra is the 7th sign, so longitudes 180 to 210.
    base = 6 * 30
    assert degree_sign(base + 1.5) == "Aries"
    assert degree_sign(base + 12.5) == "Pisces"
    assert degree_sign(base + 13.5) == "Aries"
    assert degree_sign(base + 24.5) == "Pisces"
    assert degree_sign(base + 25.5) == "Aries"
    assert degree_sign(base + 29.5) == "Leo"


def test_zero_degree_has_no_degree_sign():
    assert degree_sign(0.4) is None
    assert degree_pass(0.4) is None
    p = degree_profile(0.4)
    assert p["is_zero"] is True
    assert p["degree_ruler"] is None


def test_anaretic_flag():
    p = degree_profile(29.7)
    assert p["is_anaretic"] is True
    assert p["degree"] == 29


def test_degree_number_truncates_not_rounds():
    # 22 degrees 59 arcminutes is still the 22 degree, not the 23.
    assert degree_number(6 * 30 + 22.983) == 22
    assert degree_sign(6 * 30 + 22.983) == "Capricorn"


def test_pass_boundaries():
    base = 4 * 30
    assert degree_pass(base + 1.0) == 1
    assert degree_pass(base + 12.0) == 1
    assert degree_pass(base + 13.0) == 2
    assert degree_pass(base + 24.0) == 2
    assert degree_pass(base + 25.0) == 3
    assert degree_pass(base + 29.0) == 3


def test_position_in_pass_and_range():
    # Scorpio 21: 13 Aries ... 21 is the ninth sign of the second pass.
    p = degree_profile(7 * 30 + 21.46)
    assert (p["degree_sign"], p["pass"], p["position_in_pass"], p["pass_range"]) == ("Sagittarius", 2, 9, [13, 24])
    # The third pass stops at 29, there is no 30th whole degree.
    p = degree_profile(29.9)
    assert (p["degree_sign"], p["pass"], p["position_in_pass"], p["pass_range"]) == ("Leo", 3, 5, [25, 29])
    p = degree_profile(0.2)
    assert p["position_in_pass"] is None and p["pass_range"] is None


def test_element_and_modality_relationships():
    # Scorpio (Fixed Water) at 21, a Sagittarius (Mutable Fire) degree.
    p = degree_profile(7 * 30 + 21.46)
    assert (p["sign_element"], p["sign_modality"]) == ("Water", "Fixed")
    assert (p["element_relationship"], p["modality_relationship"]) == ("contrasting", "different")
    # Libra (Air) at 1, an Aries (Fire) degree: complementary, both Cardinal.
    p = degree_profile(6 * 30 + 1.2)
    assert (p["element_relationship"], p["modality_relationship"]) == ("complementary", "same")
    # Libra at 7, a Libra degree: doubled.
    p = degree_profile(6 * 30 + 7.2)
    assert p["same_sign"] and p["element_relationship"] == "same"
    # Every pairing of elements is classified, and symmetrically.
    from src.degree_theory import element_relationship, ELEMENTS
    els = set(ELEMENTS.values())
    for a in els:
        for b in els:
            assert element_relationship(a, b) == element_relationship(b, a)
    assert sum(element_relationship(a, b) == "complementary" for a in els for b in els) == 4


def test_every_degree_resolves_and_has_a_ruler():
    for sign_idx in range(12):
        for d in range(1, 30):
            lon = sign_idx * 30 + d + 0.5
            ds = degree_sign(lon)
            assert ds in SIGNS
            assert degree_profile(lon)["degree_ruler"] == TRADITIONAL_RULERS[ds]


def test_same_sign_doubling_is_flagged():
    # Aries 1 is an Aries degree in Aries.
    p = degree_profile(1.5)
    assert p["same_sign"] is True
    assert any("doubled" in n for n in p["notes"])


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
