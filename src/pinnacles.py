"""
Pinnacles and challenges — a different lineage from the Divine Triangle.

These are not in Javane and Bunker. The method is Juno Jordan's, set out in
Numerology: The Romance in Your Name (1965), in the chapters on timing the
future and the hidden challenge, and it is standard across most modern
Pythagorean numerology. Kept in its own module so the two traditions are
never silently blended in one reading.

A pinnacle is a long chapter of life with a climate of its own. A challenge
is the recurring obstacle running underneath it.

Both are built from the birth date reduced in three parts:

    pinnacles                       challenges
    1st  month + day                1st  |month - day|
    2nd  day + year                 2nd  |day - year|
    3rd  1st + 2nd                  3rd  |1st - 2nd|
    4th  month + year               4th  |month - year|

The first pinnacle runs from birth to age 36 minus the Life Lesson number,
and each of the next three lasts nine years. Other schools time this
differently; this module implements the common version and exposes the
boundary ages so a caller can show its working rather than assert it.
"""

from datetime import date

from .numerology import life_path, reduce


def _parts(birth: date) -> tuple[int, int, int]:
    """Month, day and year each reduced on their own. Masters preserved."""
    return (reduce(birth.month),
            reduce(birth.day),
            reduce(sum(int(c) for c in str(birth.year))))


def pinnacle_numbers(birth: date) -> list[int]:
    m, d, y = _parts(birth)
    first = reduce(m + d)
    second = reduce(d + y)
    return [first, second, reduce(first + second), reduce(m + y)]


def challenge_numbers(birth: date) -> list[int]:
    """
    Absolute differences, never reduced and never treated as master numbers.
    A challenge of 0 is a real result, not a missing value: it is read as
    having no single besetting weakness, and having to choose a direction
    without one.
    """
    m, d, y = _parts(birth)
    first = abs(m - d)
    second = abs(d - y)
    return [first, second, abs(first - second), abs(m - y)]


def pinnacle_ages(birth: date) -> list[tuple[int, int | None]]:
    """(start_age, end_age) per pinnacle. The last one has no end."""
    end_first = 36 - life_path(birth)
    return [(0, end_first),
            (end_first, end_first + 9),
            (end_first + 9, end_first + 18),
            (end_first + 18, None)]


def current_pinnacle(birth: date, on_date: date) -> int:
    """Index 0 to 3 of the pinnacle in force on a given date."""
    age = on_date.year - birth.year - (
        (on_date.month, on_date.day) < (birth.month, birth.day))
    for i, (start, end) in enumerate(pinnacle_ages(birth)):
        if end is None or start <= age < end:
            return i
    return 3


def pinnacles_report(birth: date, on_date: date | None = None) -> dict:
    nums = pinnacle_numbers(birth)
    ages = pinnacle_ages(birth)
    chal = challenge_numbers(birth)
    out = {
        "pinnacles": [
            {"index": i + 1, "number": nums[i],
             "start_age": ages[i][0], "end_age": ages[i][1],
             "challenge": chal[i]}
            for i in range(4)
        ],
        "source": "Juno Jordan, Numerology: The Romance in Your Name (1965)",
    }
    if on_date:
        out["current_index"] = current_pinnacle(birth, on_date) + 1
    return out
