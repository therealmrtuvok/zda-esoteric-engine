"""
Tests for the shared number core, and for the arithmetic facts it asserts.

The point of several of these is to prove by enumeration what the module only
claims in a docstring. A comment saying "a 22 pinnacle can only be the third
one" is worth nothing if a future edit to _parts() quietly breaks it.
"""
import json
import os
import sys
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.number_core import (CHALLENGE_FREQUENCY, CHALLENGE_VALUES,
                             CHALLENGE_WORK, CONTEXTS, LIFE_PATH_VALUES,
                             NUMBER_CORE, PINNACLE_22_ONLY_INDEX,
                             PINNACLE_FREQUENCY, PINNACLE_VALUES,
                             UnknownNumber, compose, validate)
from src.pinnacles import challenge_numbers, pinnacle_numbers

# A span wide enough to hit every month, every day-of-month and a good range of
# year sums. Kept modest so the suite stays fast.
START, END = date(1940, 1, 1), date(2026, 1, 1)


def _every_birth_date():
    d = START
    while d < END:
        yield d
        d += timedelta(days=1)


def test_validate_clean():
    problems = validate()
    assert problems == [], problems


def test_compose_every_valid_pair():
    for ctx_name, ctx in CONTEXTS.items():
        for n in ctx["values"]:
            out = compose(n, ctx_name)
            assert out["number"] == n
            assert out["title"].strip()
            assert out["essence"].strip()
            if ctx["pole"] == "shadow":
                assert out["reads_as"].strip()
                assert out["work"].strip()
                assert "gift" not in out, "a challenge must not offer the gift pole"
            else:
                assert out["gift"].strip()
                assert out["shadow"].strip()


def test_compose_rejects_impossible_combinations():
    for number, ctx in ((0, "life_path"), (0, "pinnacle"), (0, "cycle"),
                        (33, "pinnacle"), (33, "challenge"),
                        (11, "challenge"), (22, "challenge"),
                        (9, "nonsense")):
        try:
            compose(number, ctx)
        except UnknownNumber:
            pass
        else:
            raise AssertionError(f"compose({number}, {ctx!r}) should have raised")


def test_challenge_titles_match_life_path_titles():
    """number_core must never contradict interpretations.LIFE_PATHS."""
    from src.interpretations import LIFE_PATHS
    for n, (title, _lesson) in LIFE_PATHS.items():
        assert NUMBER_CORE[n]["title"] == title, (
            f"{n}: {NUMBER_CORE[n]['title']!r} != {title!r}")


def test_real_challenges_are_always_zero_to_eight():
    """Enumerated, not assumed. This is what the _parts() fix bought."""
    seen = set()
    for d in _every_birth_date():
        seen.update(challenge_numbers(d))
    assert seen <= CHALLENGE_VALUES, sorted(seen - CHALLENGE_VALUES)
    assert seen == CHALLENGE_VALUES, (
        f"unreached challenge values {sorted(CHALLENGE_VALUES - seen)}")


def test_real_pinnacles_stay_inside_declared_values():
    seen = set()
    for d in _every_birth_date():
        seen.update(pinnacle_numbers(d))
    assert seen <= PINNACLE_VALUES, sorted(seen - PINNACLE_VALUES)
    assert 33 not in seen, "33 cannot occur as a pinnacle"


def test_twenty_two_pinnacle_only_ever_third():
    """P3 = P1 + P2, so only the third pinnacle can reach 11 + 11."""
    found = False
    for d in _every_birth_date():
        nums = pinnacle_numbers(d)
        for i, n in enumerate(nums, start=1):
            if n == 22:
                found = True
                assert i == PINNACLE_22_ONLY_INDEX, (
                    f"{d}: 22 pinnacle in position {i}")
    assert found, "no 22 pinnacle in the sample; the test proves nothing"


def test_every_producible_value_has_copy():
    """No birth date can land on a number with no meaning attached."""
    for d in _every_birth_date():
        for n in pinnacle_numbers(d):
            compose(n, "pinnacle")
        for c in challenge_numbers(d):
            compose(c, "challenge")


def test_frequencies_are_plausible():
    for table, values in ((CHALLENGE_FREQUENCY, CHALLENGE_VALUES),
                          (PINNACLE_FREQUENCY, PINNACLE_VALUES)):
        assert set(table) == set(values)
        total = sum(table.values())
        assert 99.0 < total < 101.0, f"frequencies sum to {total}"
    # The skew is the whole reason the table exists.
    assert CHALLENGE_FREQUENCY[1] > 4 * CHALLENGE_FREQUENCY[8]


def test_house_style():
    text = json.dumps([NUMBER_CORE, CHALLENGE_WORK, CONTEXTS],
                      ensure_ascii=False, default=str)
    assert "—" not in text, "em dash in reference copy"
    for banned in ("BodyGraph", "Bodygraph", "Rave Mandala", "Rave Chart",
                   "Jovian"):
        assert banned not in text, banned


def test_no_borrowed_challenge_labels():
    """
    The engine deliberately asserts no naming convention for challenges, since
    the sources disagree and the labels are not traceable to a citable text.
    If someone adds them later it should be a decision, not a drift.
    """
    text = json.dumps([NUMBER_CORE, CHALLENGE_WORK], ensure_ascii=False)
    for label in ("challenge of tolerance", "challenge of assertion"):
        assert label not in text.lower(), label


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
