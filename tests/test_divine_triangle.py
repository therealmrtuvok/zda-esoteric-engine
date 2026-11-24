"""Acceptance tests for the Divine Triangle and pinnacle layers.

Test names are invented, not anyone's, and the arithmetic in each case was
worked out by hand before being written down.
"""

import datetime as dt
import os
import sys

# Every other test file does this so it runs without PYTHONPATH set.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.divine_triangle import (
    LETTER_VALUE, reduce_master, letters, split_vowels, soul_number,
    outer_personality_number, path_of_destiny_number, karmic_lessons,
    letter_tally, maturity_number, divine_triangle, compare_names,
)
from src.pinnacles import (
    pinnacle_numbers, challenge_numbers, pinnacle_ages, current_pinnacle,
)


def test_pythagorean_letter_values():
    assert LETTER_VALUE["A"] == 1 and LETTER_VALUE["I"] == 9
    assert LETTER_VALUE["J"] == 1 and LETTER_VALUE["R"] == 9
    assert LETTER_VALUE["S"] == 1 and LETTER_VALUE["Z"] == 8


def test_masters_survive_reduction():
    assert reduce_master(11) == 11
    assert reduce_master(29) == 11        # 2 + 9 = 11, stop
    assert reduce_master(44) == 44
    assert reduce_master(48) == 3         # 4 + 8 = 12, then 3


def test_letters_strips_punctuation_and_spaces():
    assert letters("O'Brien-Smith Jr") == "OBRIENSMITHJR"


def test_y_is_a_vowel_only_when_carrying_the_sound():
    # Robyn: the Y is the vowel. Maya: the Y follows a vowel, so it is not.
    assert "Y" in split_vowels("Robyn")[0]
    assert "Y" in split_vowels("Maya")[1]
    # And the stricter convention puts every Y in the consonants.
    assert "Y" in split_vowels("Robyn", y_as_vowel=False)[1]


def test_worked_example_by_hand():
    # John Paul Smith: letters total 58 -> 13 -> 4.
    # Vowels O A U I = 6 + 1 + 3 + 9 = 19 -> 10 -> 1.
    # Consonants therefore 58 - 19 = 39 -> 12 -> 3.
    name = "John Paul Smith"
    assert path_of_destiny_number(name) == 4
    assert soul_number(name) == 1
    assert outer_personality_number(name) == 3


def test_soul_number_keeps_a_master():
    # Ann Lee vowels A E E = 1 + 5 + 5 = 11, which must not reduce to 2.
    assert soul_number("Ann Lee") == 11


def test_karmic_lessons_are_the_absent_digits():
    # Ann Lee carries only the values 1, 3 and 5.
    assert karmic_lessons("Ann Lee") == [2, 4, 6, 7, 8, 9]
    tally = letter_tally("Ann Lee")
    assert tally[5] == 4 and tally[2] == 0   # N, N, E, E all carry 5


def test_a_full_name_can_have_no_karmic_lessons():
    assert karmic_lessons("John Paul Smith") == []


def test_maturity_is_life_lesson_plus_destiny():
    assert maturity_number(4, 4) == 8
    assert maturity_number(9, 2) == 11    # master preserved


def test_divine_triangle_assembles_the_four_numbers():
    r = divine_triangle("John Paul Smith", dt.date(1990, 1, 1))
    assert r["life_lesson"] == 3
    assert r["path_of_destiny"] == 4
    assert r["soul"] == 1
    assert r["outer_personality"] == 3
    assert r["maturity"] == 7


def test_compare_names_lists_only_what_changed():
    r = compare_names("Ann Lee", "Ann Smith", dt.date(1990, 1, 1))
    assert r["birth_name"]["soul"] == 11
    assert "soul" in r["changed"] or "path_of_destiny" in r["changed"]
    # The life lesson comes from the date, so it can never differ.
    assert r["birth_name"]["life_lesson"] == r["current_name"]["life_lesson"]


def test_pinnacles_by_hand():
    # 1 Jan 1990: month 1, day 1, year 1+9+9+0 = 19 -> 10 -> 1.
    # 1st 1+1 = 2, 2nd 1+1 = 2, 3rd 2+2 = 4, 4th 1+1 = 2.
    b = dt.date(1990, 1, 1)
    assert pinnacle_numbers(b) == [2, 2, 4, 2]


def test_challenges_can_be_zero_and_are_never_masters():
    b = dt.date(1990, 1, 1)
    assert challenge_numbers(b) == [0, 0, 0, 0]
    # A challenge is a difference, so it can never exceed 8.
    for d in (dt.date(1994, 10, 16), dt.date(1991, 9, 13), dt.date(1964, 1, 14)):
        assert all(0 <= c <= 8 for c in challenge_numbers(d))


def test_first_pinnacle_ends_at_36_minus_life_lesson():
    b = dt.date(1990, 1, 1)          # life lesson 3
    ages = pinnacle_ages(b)
    assert ages[0] == (0, 33)
    assert ages[1] == (33, 42)
    assert ages[3][1] is None


def test_current_pinnacle_moves_on_the_birthday():
    b = dt.date(1990, 1, 1)          # first pinnacle ends at 33
    assert current_pinnacle(b, dt.date(2022, 12, 31)) == 0   # still 32
    assert current_pinnacle(b, dt.date(2023, 1, 1)) == 1     # turns 33


if __name__ == "__main__":
    # Without this block, running this file as a script defined 15 tests and
    # executed none of them, exiting 0. The suite is run by shelling out to
    # each test file because pytest is not installed, so these 15 were dead
    # for their whole life. One of them asserts that no challenge exceeds 8,
    # which would have caught the master-number leak in pinnacles._parts()
    # the day it was introduced.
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
