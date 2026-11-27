"""
Reading a house through its lord.

The technique matters because most houses in most charts are empty, so a
reading that discusses only the occupied ones is silent about most of a
life. The sign on the house gives the lord, and the lord's own position
says how that area of life actually operates.

What these tests pin hardest is the honesty of the output rather than the
interpretation: that emptiness and the lord's dignity stay two separate
facts instead of collapsing into "empty means easy", that bodies which rule
nothing are never returned as a lord, and that a house whose lord was not
supplied reports None rather than guessing or crashing.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.house_rulers import (                           # noqa: E402
    EXALTATION, NODES, OWN_SIGNS, RULERS, dignity, house_rulers,
    ruler_summary, sign_of, whole_sign_house_of,
)
from src.astrology import SIGNS                          # noqa: E402

# Libra rising, one planet per sign where it helps. Longitudes only.
LIBRA_ASC = 207.66


def _by_house(rulers):
    return {r["house"]: r for r in rulers}


# ── structure ──────────────────────────────────────────────────────────

def test_always_twelve_houses_in_order():
    rs = house_rulers(LIBRA_ASC, {})
    assert [r["house"] for r in rs] == list(range(1, 13))


def test_signs_run_zodiacally_from_the_ascendant_sign():
    rs = house_rulers(LIBRA_ASC, {})
    assert rs[0]["sign"] == "Libra"
    assert [r["sign"] for r in rs] == [SIGNS[(6 + i) % 12] for i in range(12)]


def test_the_lord_of_each_house_is_its_signs_ruler():
    rs = house_rulers(LIBRA_ASC, {})
    for r in rs:
        assert r["lord"] == RULERS[r["sign"]]


def test_a_planet_in_the_ascendant_sign_is_in_the_first_house():
    assert whole_sign_house_of(200.0, LIBRA_ASC) == 1
    assert whole_sign_house_of(229.9, LIBRA_ASC) == 2


def test_whole_sign_houses_ignore_the_degree_of_the_ascendant():
    """Late and early ascendants in the same sign give the same houses."""
    for asc in (180.1, 207.66, 209.99):
        assert whole_sign_house_of(195.0, asc) == 1
        assert whole_sign_house_of(255.0, asc) == 3


def test_houses_wrap_past_zero_aries():
    # Libra rising: Pisces is the 6th, Aries the 7th.
    assert whole_sign_house_of(359.9, LIBRA_ASC) == 6
    assert whole_sign_house_of(0.1, LIBRA_ASC) == 7


def test_an_ascendant_at_exactly_360_behaves_as_zero():
    assert whole_sign_house_of(5.0, 360.0) == 1
    rs = house_rulers(360.0, {})
    assert rs[0]["sign"] == "Aries"


# ── occupancy ──────────────────────────────────────────────────────────

def test_empty_is_true_only_with_no_occupants():
    rs = _by_house(house_rulers(LIBRA_ASC, {"venus": 200.0}))
    assert rs[1]["empty"] is False and rs[1]["occupants"] == ["venus"]
    assert rs[2]["empty"] is True and rs[2]["occupants"] == []


def test_occupants_are_sorted_so_output_is_stable():
    rs = _by_house(house_rulers(LIBRA_ASC, {"venus": 200.0, "jupiter": 205.0,
                                            "mercury": 201.0}))
    assert rs[1]["occupants"] == ["jupiter", "mercury", "venus"]


def test_a_house_holding_only_nodes_is_flagged_rather_than_decided():
    """
    Whether a node alone empties a house is tradition-dependent, so both
    facts are reported and neither is resolved here.
    """
    rs = _by_house(house_rulers(LIBRA_ASC, {"ketu": 21.0}))
    seventh = rs[7]
    assert seventh["occupants"] == ["ketu"]
    assert seventh["empty"] is False
    assert seventh["node_only"] is True


def test_a_house_with_a_planet_and_a_node_is_not_node_only():
    rs = _by_house(house_rulers(LIBRA_ASC, {"ketu": 21.0, "mars": 25.0}))
    assert rs[7]["node_only"] is False


def test_an_empty_house_is_never_node_only():
    for r in house_rulers(LIBRA_ASC, {}):
        assert r["empty"] is True and r["node_only"] is False


# ── who can be a lord ──────────────────────────────────────────────────

def test_nodes_are_never_returned_as_a_lord():
    rs = house_rulers(LIBRA_ASC, {n: 10.0 for n in NODES})
    assert not any(r["lord"] in {"Rahu", "Ketu", "TrueNode"} for r in rs)
    # and supplying only nodes locates no lords at all
    assert all(r["lord_house"] is None for r in rs)


def test_the_outer_planets_occupy_but_rule_nothing():
    rs = _by_house(house_rulers(LIBRA_ASC, {"pluto": 200.0, "uranus": 235.0}))
    assert rs[1]["occupants"] == ["pluto"]
    assert set(RULERS.values()) == {"Sun", "Moon", "Mars", "Mercury",
                                    "Jupiter", "Venus", "Saturn"}


def test_a_house_whose_lord_was_not_supplied_reports_none_not_a_guess():
    rs = _by_house(house_rulers(LIBRA_ASC, {"venus": 200.0}))
    second = rs[2]                       # Scorpio, lord Mars, not supplied
    assert second["lord"] == "Mars"
    assert second["lord_house"] is None
    assert second["lord_sign"] is None
    assert second["lord_dignity"] is None


def test_a_planet_ruling_two_houses_routes_both_to_the_same_place():
    """Mars rules Aries and Scorpio, so the 2nd and 7th share its fate."""
    rs = _by_house(house_rulers(LIBRA_ASC, {"mars": 102.77}))
    assert rs[2]["lord"] == rs[7]["lord"] == "Mars"
    assert rs[2]["lord_house"] == rs[7]["lord_house"] == 10


def test_lord_in_own_house_is_detected():
    rs = _by_house(house_rulers(LIBRA_ASC, {"venus": 204.0}))
    assert rs[1]["lord_in_own_house"] is True
    assert rs[8]["lord_in_own_house"] is False      # Taurus, same lord


# ── dignity ────────────────────────────────────────────────────────────

def test_exaltation_is_reported_with_the_distance_to_exact():
    d = dignity("Saturn", 180.0 + 20.0)             # Libra 20, exact
    assert d["state"] == "exalted" and d["degrees_from_exact"] == 0.0
    d = dignity("Saturn", 180.0 + 14.0)
    assert d["state"] == "exalted" and d["degrees_from_exact"] == 6.0


def test_debilitation_is_the_opposite_sign_of_exaltation():
    for planet, (sign, degree) in EXALTATION.items():
        opp = SIGNS[(SIGNS.index(sign) + 6) % 12]
        lon = SIGNS.index(opp) * 30 + degree
        assert dignity(planet, lon)["state"] == "debilitated", planet


def test_own_sign_is_reported_for_every_classical_ruler():
    """
    Mercury is the one ruler that exalts in a sign it owns, so there `state`
    reads "exalted"; everywhere else own sign is the strongest claim. The
    own_sign flag has to be true in both cases regardless.
    """
    for planet, signs in OWN_SIGNS.items():
        for sign in signs:
            lon = SIGNS.index(sign) * 30 + 15.0
            d = dignity(planet, lon)
            assert d["own_sign"] is True, (planet, sign, d)
            expected = "exalted" if (planet, sign) == ("Mercury", "Virgo") else "own sign"
            assert d["state"] == expected, (planet, sign, d)


def test_mercury_in_virgo_keeps_both_dignities():
    """Precedence picks one word for `state`; it must not delete the other
    fact, because "exalted and at home" is a different reading from either."""
    d = dignity("Mercury", 150.0 + 15.0)
    assert d["state"] == "exalted"
    assert d["degrees_from_exact"] == 0.0
    assert d["own_sign"] is True


def test_mercury_virgo_is_the_only_overlap_between_the_tables():
    """A guard against the tables drifting: if a second collision appears,
    the precedence comment in dignity() has stopped being true."""
    overlap = {(p, s) for p, (s, _d) in EXALTATION.items()
               if s in OWN_SIGNS.get(p, ())}
    assert overlap == {("Mercury", "Virgo")}


def test_own_sign_is_false_for_a_planet_merely_exalted():
    assert dignity("Saturn", 180.0 + 20.0)["own_sign"] is False
    assert dignity("Jupiter", 90.0 + 5.0)["own_sign"] is False


def test_everything_else_is_neutral_and_says_so_without_overclaiming():
    d = dignity("Mars", 65.0)                       # Gemini
    assert d["state"] == "neutral"
    assert d["degrees_from_exact"] is None


def test_dignity_reports_the_sign_and_degree_it_used():
    d = dignity("Venus", 204.0)
    assert d["sign"] == "Libra" and d["degree"] == 24.0


def test_sign_of_wraps():
    assert sign_of(0.0) == "Aries"
    assert sign_of(360.0) == "Aries"
    assert sign_of(-1.0) == "Pisces"


# ── summary ────────────────────────────────────────────────────────────

def test_summary_separates_empty_from_occupied():
    rs = house_rulers(LIBRA_ASC, {"venus": 200.0, "mars": 102.77})
    s = ruler_summary(rs)
    assert set(s["empty_houses"]) | set(s["occupied_houses"]) == set(range(1, 13))
    assert not set(s["empty_houses"]) & set(s["occupied_houses"])


def test_summary_reports_which_houses_collect_the_most_lords():
    """
    A house holding several lords is where a disproportionate share of the
    chart's business is transacted, which is the single most useful thing
    this technique surfaces.
    """
    planets = {"venus": 204.0, "mercury": 189.0, "jupiter": 204.4}
    s = ruler_summary(house_rulers(LIBRA_ASC, planets))
    # Venus rules 1 and 8, Mercury rules 9 and 12, Jupiter rules 3 and 6.
    assert s["houses_collecting_lords"][1] == [1, 3, 6, 8, 9, 12]


def test_summary_omits_houses_whose_lord_is_unlocated():
    s = ruler_summary(house_rulers(LIBRA_ASC, {}))
    assert s["houses_collecting_lords"] == {}
    assert s["empty_houses"] == list(range(1, 13))


def test_emptiness_and_dignity_stay_separate_facts():
    """
    The claim "empty means easier" is not encoded, deliberately. An empty
    house with a debilitated lord is quiet, not easy, and the output has to
    let a reader see both halves rather than returning a verdict.
    """
    rs = _by_house(house_rulers(LIBRA_ASC, {"mars": 102.77}))
    second = rs[2]
    assert second["empty"] is True
    assert second["lord_dignity"]["state"] == "debilitated"
    assert "easy" not in str(second).lower()
    assert "difficult" not in str(second).lower()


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
