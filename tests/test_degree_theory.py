"""Acceptance tests for the degree theory layer."""

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from src.degree_theory import (
    degree_number, degree_sign, degree_pass, degree_profile, TRADITIONAL_RULERS,
    MODERN_RULERS, chart_degree_theory, format_degree_line,
)
from src.astrology import SIGNS


def sign_degree_to_longitude(sign: str, degree: float) -> float:
    """Ecliptic longitude of a whole degree within a sign, nudged off the edge."""
    return SIGNS.index(sign) * 30 + degree + 0.5


class _StubPlanet:
    def __init__(self, longitude):
        self.longitude = longitude


class _StubChart:
    """Only what chart_degree_theory reads, so this stays off the ephemeris."""
    def __init__(self):
        self.planets = {"Sun": _StubPlanet(sign_degree_to_longitude("Libra", 24)),
                        "Moon": _StubPlanet(sign_degree_to_longitude("Aries", 3))}
        self.ascendant = sign_degree_to_longitude("Scorpio", 21)
        self.mc = sign_degree_to_longitude("Leo", 11)


def _sample_chart():
    return _StubChart()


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


# ---------------------------------------------------------------------------
# The full 29 row table, and the two rulership systems
# ---------------------------------------------------------------------------
DEGREE_TABLE = {
    1: "Aries", 2: "Taurus", 3: "Gemini", 4: "Cancer", 5: "Leo", 6: "Virgo",
    7: "Libra", 8: "Scorpio", 9: "Sagittarius", 10: "Capricorn",
    11: "Aquarius", 12: "Pisces", 13: "Aries", 14: "Taurus", 15: "Gemini",
    16: "Cancer", 17: "Leo", 18: "Virgo", 19: "Libra", 20: "Scorpio",
    21: "Sagittarius", 22: "Capricorn", 23: "Aquarius", 24: "Pisces",
    25: "Aries", 26: "Taurus", 27: "Gemini", 28: "Cancer", 29: "Leo",
}


def test_every_degree_matches_the_published_table():
    # checked from every sign, not just Aries, so the sign offset cannot hide a bug
    for sign_index in range(12):
        base = sign_index * 30
        for n, expected in DEGREE_TABLE.items():
            assert degree_sign(base + n + 0.5) == expected, (sign_index, n)


def test_modern_rulers_differ_only_on_the_three_outer_signs():
    from src.degree_theory import MODERN_RULERS
    differing = {s for s in TRADITIONAL_RULERS
                 if TRADITIONAL_RULERS[s] != MODERN_RULERS[s]}
    assert differing == {"Scorpio", "Aquarius", "Pisces"}
    assert MODERN_RULERS["Scorpio"] == "Pluto"
    assert MODERN_RULERS["Aquarius"] == "Uranus"
    assert MODERN_RULERS["Pisces"] == "Neptune"


def test_ruler_system_switches_degree_ruler_and_reports_both():
    lon = 7 * 30 + 20.5          # Scorpio 20, a Scorpio degree
    trad = degree_profile(lon)
    mod = degree_profile(lon, rulers="modern")
    assert trad["degree_sign"] == mod["degree_sign"] == "Scorpio"
    assert trad["degree_ruler"] == "Mars"
    assert mod["degree_ruler"] == "Pluto"
    # both readings always travel with the profile, whichever system is asked for
    for p in (trad, mod):
        assert p["degree_ruler_traditional"] == "Mars"
        assert p["degree_ruler_modern"] == "Pluto"
    assert trad["ruler_system"] == "traditional"
    assert mod["ruler_system"] == "modern"


def test_traditional_stays_the_default():
    lon = 10 * 30 + 23.0         # Aquarius 23, an Aquarius degree
    assert degree_profile(lon)["degree_ruler"] == "Saturn"
    assert degree_profile(lon)["ruler_system"] == "traditional"


def test_sign_ruler_follows_the_chosen_system():
    lon = 7 * 30 + 5.0           # Scorpio 5
    assert degree_profile(lon)["sign_ruler"] == "Mars"
    assert degree_profile(lon, rulers="modern")["sign_ruler"] == "Pluto"


def test_zero_degree_has_no_ruler_in_either_system():
    for r in ("traditional", "modern"):
        p = degree_profile(7 * 30 + 0.4, rulers=r)
        assert p["degree_ruler"] is None
        assert p["degree_ruler_traditional"] is None
        assert p["degree_ruler_modern"] is None


def test_unknown_ruler_system_is_rejected():
    import pytest
    with pytest.raises(ValueError):
        degree_profile(100.0, rulers="hellenistic")


# --- both overlays, where the two rulership systems disagree ---

DIVERGENT_DEGREES = [8, 11, 12, 20, 23, 24]   # Scorpio, Aquarius, Pisces degrees


def test_both_is_accepted_and_keeps_traditional_as_the_primary():
    p = degree_profile(sign_degree_to_longitude("Libra", 8), rulers="both")
    assert p["ruler_system"] == "both"
    assert p["degree_sign"] == "Scorpio"
    assert p["degree_ruler"] == "Mars"
    assert p["degree_ruler_traditional"] == "Mars"
    assert p["degree_ruler_modern"] == "Pluto"


def test_overlays_list_both_rulers_only_where_they_diverge():
    for n in range(1, 30):
        p = degree_profile(sign_degree_to_longitude("Aries", n), rulers="both")
        overlays = p["degree_ruler_overlays"]
        if n in DIVERGENT_DEGREES:
            assert p["degree_rulers_diverge"] is True
            assert [o["system"] for o in overlays] == ["traditional", "modern"]
            assert overlays[0]["ruler"] != overlays[1]["ruler"]
        else:
            assert p["degree_rulers_diverge"] is False
            assert overlays == [{"system": "both", "ruler": p["degree_ruler_traditional"]}]


def test_divergent_degrees_are_exactly_the_three_outer_signs():
    found = [n for n in range(1, 30)
             if degree_profile(sign_degree_to_longitude("Leo", n),
                               rulers="both")["degree_rulers_diverge"]]
    assert found == DIVERGENT_DEGREES
    signs = {degree_profile(sign_degree_to_longitude("Leo", n))["degree_sign"]
             for n in found}
    assert signs == {"Scorpio", "Aquarius", "Pisces"}


def test_sign_ruler_overlays_track_the_sign_not_the_degree():
    p = degree_profile(sign_degree_to_longitude("Pisces", 5), rulers="both")
    assert p["sign_rulers_diverge"] is True
    assert p["sign_ruler_traditional"] == "Jupiter"
    assert p["sign_ruler_modern"] == "Neptune"
    q = degree_profile(sign_degree_to_longitude("Libra", 5), rulers="both")
    assert q["sign_rulers_diverge"] is False
    assert q["sign_ruler_overlays"] == [{"system": "both", "ruler": "Venus"}]


def test_both_adds_a_note_naming_each_system():
    p = degree_profile(sign_degree_to_longitude("Libra", 11), rulers="both")
    note = " ".join(p["notes"])
    assert "Saturn" in note and "Uranus" in note
    # the same degree under a single system stays quiet about the other
    q = degree_profile(sign_degree_to_longitude("Libra", 11), rulers="traditional")
    assert "Uranus" not in " ".join(q["notes"])


def test_zero_degree_has_no_overlays():
    p = degree_profile(sign_degree_to_longitude("Scorpio", 0), rulers="both")
    assert p["degree_ruler_overlays"] == []
    assert p["degree_rulers_diverge"] is False


def test_overlays_are_reported_under_every_system_not_just_both():
    for system in ("traditional", "modern", "both"):
        p = degree_profile(sign_degree_to_longitude("Aries", 8), rulers=system)
        assert p["degree_ruler_overlays"] == [
            {"system": "traditional", "ruler": "Mars"},
            {"system": "modern", "ruler": "Pluto"},
        ]


def test_format_degree_line_names_both_rulers_only_under_both():
    lon = sign_degree_to_longitude("Libra", 24)
    both = format_degree_line("Sun", degree_profile(lon, rulers="both"))
    assert "Jupiter traditionally and Neptune in the modern set" in both
    trad = format_degree_line("Sun", degree_profile(lon, rulers="traditional"))
    assert trad.endswith("ruled by Jupiter")


def test_chart_degree_theory_passes_both_through():
    chart = _sample_chart()
    out = chart_degree_theory(chart, rulers="both")
    assert out
    assert all(p["ruler_system"] == "both" for p in out.values())
