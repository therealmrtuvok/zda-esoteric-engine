"""
Pinnacles and challenges — a different lineage from the Divine Triangle.

These are not in Javane and Bunker. The method is Juno Jordan's, set out in
Numerology: The Romance in Your Name (1965), in the chapters on timing the
future and the hidden challenge, and it is standard across most modern
Pythagorean numerology. Kept in its own module so the two traditions are
never silently blended in one reading.

A pinnacle is a long chapter of life with a climate of its own. A challenge
is the recurring obstacle running underneath it.

Naming conventions for challenges vary between schools and this module
deliberately asserts none. Decks and websites label them ("the challenge of
tolerance", "the challenge of assertion") but the labels disagree across
sources, and the one case that could be checked put "assertion" on 1 rather
than 2. The numbers are arithmetic; the names are not, so the meaning text
lives in number_core.py as the engine's own copy.

Two arithmetic facts worth stating rather than implying:

  * A 22 pinnacle can only ever be the third one. P3 = P1 + P2, and each of
    the others is a sum of two single digits, so only P3 can reach 22. Anyone
    with a 22 pinnacle has it in mid-life, never earlier and never later.
  * A 2 pinnacle is rare, about 2% against roughly 11% for most values,
    because any sum totalling 11 stays an 11 rather than reducing to 2. The
    master absorbs nearly the whole 2 population, which is also why an 11
    pinnacle is common at about 9%.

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

from .number_core import compose
from .numerology import life_path, reduce


def _parts(birth: date) -> tuple[int, int, int]:
    """
    Month, day and year each reduced to a single digit, 1 to 9.

    Masters are NOT preserved here, and that is deliberate. Every source for
    this method reduces the three parts to single digits before combining them,
    and preserving masters in the inputs breaks both outputs:

      * Challenges. A challenge is |a - b|. With masters in the inputs, 22
        January produced |22 - 1| = 21, and 22 November produced |11 - 22| = 11.
        A challenge of 21 is meaningless in every school, and an 11 challenge is
        a leaked master, not a master number. Single digits bound challenges to
        0 through 8, which is what challenge_numbers() has always claimed.

      * Pinnacles. Keeping a master in an input SUPPRESSES the master that
        belongs in the output. Born 11 September: reduce(11) kept 11, so the
        first pinnacle came out 2 + 7 = 9, when the correct single-digit parts
        9 + 2 give 11. The master landed in the wrong place and ate the one in
        the right place.

    Fixing this changed roughly a quarter of all challenge sets and one
    pinnacle set in twenty, measured across every birth date from 1940 to 2025.
    """
    return (reduce(birth.month, keep_masters=False),
            reduce(birth.day, keep_masters=False),
            reduce(sum(int(c) for c in str(birth.year)), keep_masters=False))


def pinnacle_numbers(birth: date) -> list[int]:
    m, d, y = _parts(birth)
    first = reduce(m + d)
    second = reduce(d + y)
    return [first, second, reduce(first + second), reduce(m + y)]


def challenge_numbers(birth: date) -> list[int]:
    """
    Absolute differences of the single-digit parts, so always 0 to 8. Never
    reduced and never master numbers; see _parts() for why the inputs must be
    single digits for that to hold.

    A challenge of 0 is a real result, not a missing value: it is read as
    having no single besetting weakness, and having to choose a direction
    without one.

    These are not uniformly distributed. A difference of 1 has eight ways to
    occur and a difference of 8 has one, so challenge 1 is about ten times more
    common than challenge 8. number_core.CHALLENGE_FREQUENCY carries the
    measured figures; a high value is a stronger signal than a low one.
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
             "challenge": chal[i],
             "meaning": compose(nums[i], "pinnacle"),
             "challenge_meaning": compose(chal[i], "challenge")}
            for i in range(4)
        ],
        "source": "Juno Jordan, Numerology: The Romance in Your Name (1965), "
                  "for the method. Interpretation text is ZDA's own; see "
                  "number_core.py.",
    }
    if on_date:
        out["current_index"] = current_pinnacle(birth, on_date) + 1
    return out
