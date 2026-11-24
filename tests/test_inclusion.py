"""
Tests for the inclusion layer and for the /numerology response contract.

The contract tests exist because nesting the date-based numbers under a
"cycles" key silently broke the daily worker, which reads them at the top
level, and the portal fixture, which is flat. A shape change that compiles and
returns 200 is exactly the kind that reaches production.
"""
import os
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.inclusion import (AVERAGE_BAND, MISSING_PROBABILITY, NUMBER_SHARE,
                           compare_inclusion, expected_counts,
                           inclusion_table, validate)
from src.numerology import birthday_number

# Invented names, not anyone's.
BIRTH = "Mary Jane Robinson"
CURRENT = "Mary Jane Fairweather"


def test_validate_clean():
    assert validate() == [], validate()


def test_expected_counts_scale_with_length():
    a, b = expected_counts(10), expected_counts(20)
    for k in range(1, 10):
        assert abs(b[k] - 2 * a[k]) < 1e-9, k
    assert abs(sum(expected_counts(18).values()) - 18) < 0.05


def test_table_covers_every_number_and_sums_to_the_name():
    t = inclusion_table(BIRTH)
    assert set(t["numbers"]) == set(range(1, 10))
    assert sum(t["tally"].values()) == t["letters"]
    for k, row in t["numbers"].items():
        assert row["state"] in ("absent", "below", "average", "above")
        assert (row["actual"] == 0) == (row["state"] == "absent")


def test_absent_is_not_the_same_as_below():
    """Zero is a different claim from few, and only zero is a karmic lesson."""
    t = inclusion_table(BIRTH)
    for k in t["absent"]:
        assert t["numbers"][k]["actual"] == 0
        assert "absence_probability_pct" in t["numbers"][k]
    for k, row in t["numbers"].items():
        if row["state"] == "below":
            assert row["actual"] > 0


def test_rarity_weighting_separates_a_missing_8_from_a_missing_1():
    """The whole point of the layer. A missing 8 is the default case."""
    assert MISSING_PROBABILITY[8] > 50
    assert MISSING_PROBABILITY[1] < 5
    # An 8 absence must never be flagged notable; a 1 absence always must.
    no_eight = inclusion_table("Mary Jane Robinson")
    if 8 in no_eight["absent"]:
        assert 8 not in no_eight["notable_absences"]


def test_average_band_is_respected():
    t = inclusion_table(CURRENT)
    for row in t["numbers"].values():
        if row["state"] == "average":
            assert abs(row["difference"]) < AVERAGE_BAND


def test_compare_detects_a_removed_number():
    """
    The case this layer exists for: a number carried at birth, gone now.
    Constructed rather than found, so the test cannot quietly stop testing it.
    """
    # "Quincy" carries an 8 (Q); dropping it removes the only 8.
    a, b = "Quincy Adams", "Robert Adams"
    assert inclusion_table(a)["tally"][8] > 0
    assert inclusion_table(b)["tally"][8] == 0
    cmp = compare_inclusion(a, b)
    assert 8 in cmp["removed"]
    assert 8 not in cmp["gained"]
    assert "convention" in cmp


def test_compare_is_not_symmetric():
    f = compare_inclusion("Quincy Adams", "Robert Adams")
    r = compare_inclusion("Robert Adams", "Quincy Adams")
    assert f["removed"] == r["gained"]
    assert f["gained"] == r["removed"]


def test_birthday_number_keeps_masters():
    assert birthday_number(date(1994, 10, 11)) == 11
    assert birthday_number(date(1994, 10, 22)) == 22
    assert birthday_number(date(1994, 10, 16)) == 7


# ---------------------------------------------------------------------------
# /numerology response contract
# ---------------------------------------------------------------------------
def _call(**kw):
    from api.main import NumerologyRequest, numerology
    base = dict(birth_year=1990, birth_month=5, birth_day=4,
                today_year=2026, today_month=11, today_day=24)
    base.update(kw)
    return numerology(NumerologyRequest(**base))


def test_date_based_numbers_stay_at_the_top_level():
    """The daily worker reads these at the top level. Do not nest them."""
    r = _call()
    for key in ("life_path", "personal_year", "personal_month", "personal_day"):
        assert key in r, f"{key} must stay top level; the daily worker reads it there"
        assert isinstance(r[key], int)


def test_pinnacles_need_no_name():
    assert "pinnacles" in _call()


def test_name_layers_absent_without_a_name():
    r = _call()
    for key in ("divine_triangle", "inclusion", "soul_urge", "name_change"):
        assert key not in r, key


def test_name_layers_present_with_a_name():
    r = _call(current_name=CURRENT)
    assert r["operative_name"] == "current_name"
    for key in ("divine_triangle", "inclusion", "soul_urge", "expression",
                "personality", "maturity", "karmic_lessons"):
        assert key in r, key
    assert "name_change" not in r, "one name cannot produce a comparison"


def test_birth_name_alone_is_operative_when_it_is_all_there_is():
    r = _call(birth_name=BIRTH)
    assert r["operative_name"] == "birth_name"


def test_current_name_wins_when_both_are_given():
    r = _call(birth_name=BIRTH, current_name=CURRENT)
    assert r["operative_name"] == "current_name"
    assert r["soul_urge"] == r["divine_triangle"]["soul"]
    assert "name_change" in r


def test_aliases_match_the_triangle_they_alias():
    r = _call(current_name=CURRENT)
    dt = r["divine_triangle"]
    assert r["soul_urge"] == dt["soul"]
    assert r["expression"] == dt["path_of_destiny"]
    assert r["personality"] == dt["outer_personality"]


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
