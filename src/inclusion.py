"""
Inclusion: every number in a name, not only the missing ones.

divine_triangle.karmic_lessons() reports which numbers are absent from a name
and nothing else, so a name carrying one 7 and a name carrying six 7s look
identical to it. This layer compares the full letter tally against what a name
of that length should contain, and reads three states per number:

    below average    the capacity is underdeveloped; this is the work
    average          balanced in that quality
    above average    the quality intensified, often into its shadow

Where the expected counts come from
-----------------------------------
Measured, not borrowed. A number's frequency in a name is not a mystical
quantity, it is decided by how often its letters appear in real names. 1 is A,
J, S and 5 is E, N, W, which are among the commonest letters in English. 8 is
H, Q, Z, two of which are the rarest. So a 5 turns up about five times as often
as an 8, and any table that treats the nine numbers as interchangeable is
wrong before it starts.

NUMBER_SHARE below is the share of letters falling on each number, measured
over 1,306 English proper names, and MISSING_PROBABILITY is from 60,000
synthetic full names built three parts at a time, mean 16.6 letters.

Two independent checks that the figures are right:

  * The model gives a mean of 1.89 karmic lessons per full name. The only
    figure the tradition states is "the average number of karmic lessons is
    two".
  * Scaled to 18 letters these shares give 3.4, 1.6, 2.1, 1.5, 3.5, 1.2, 1.1,
    0.7, 3.1. A widely circulated reference table for an 18-letter name gives
    3, 1, 2, 1, 4, 2, 1, 1, 3. Seven of nine agree on rounding.

The two that disagree are the 2 and the 6, and the corpus is the likely
reason: it is given names only, with no surnames, and surnames are full of O,
which carries the 6. Re-measuring over real full birth names would settle it.

Why scale by length at all
--------------------------
Reference tables of this kind are published as fixed counts summing to 18,
which is a point estimate with its assumption left out. It is right for an
18-letter name and drifts either side: on a 20-letter name it under-expects by
about a tenth and starts calling ordinary counts "above average", and on a
12-letter name it over-expects by a third. Scaling removes the drift.

Rarity weighting
----------------
The part no published table carries. More than half of all names contain no 8,
so a missing 8 is the default rather than a finding. A missing 1, 5 or 9 is a
3% event. Reading those two absences with equal weight is the standard mistake
and this module reports the probability alongside the verdict so an
interpretation layer cannot make it.

Birth name against current name
-------------------------------
A convention, stated so it does not drift, not a fact:

  * The CURRENT name is operative. Soul urge, outer personality and karmic
    lessons are read from the name actually in use.
  * The BIRTH name is substrate: what is underneath, and unfinished.
  * A number present at birth and absent now is the strongest form of karmic
    lesson, because it was not merely never there, it was removed. Schools
    that read only the birth certificate cannot see this case at all.

Other schools weight these differently, and a reading that changes the
convention should say so rather than quietly pick one.

Privacy: nothing here stores or logs a name. Callers pass names in and get
numbers out.
"""

from collections import Counter

from .divine_triangle import LETTER_VALUE, letters

# Share of a name's letters landing on each number. See the module docstring
# for provenance. Sums to 1.0 within rounding.
NUMBER_SHARE: dict[int, float] = {
    1: 0.1865, 2: 0.0862, 3: 0.1143, 4: 0.0811, 5: 0.1963,
    6: 0.0671, 7: 0.0593, 8: 0.0388, 9: 0.1703,
}

# Probability that a number is absent from a full birth name, as a percentage.
MISSING_PROBABILITY: dict[int, float] = {
    1: 3.0, 2: 24.0, 3: 13.7, 4: 21.7, 5: 3.0,
    6: 31.9, 7: 35.7, 8: 52.3, 9: 3.5,
}

# How far from expected a count must sit before it stops being average. A
# convention, exposed so a caller can tighten or loosen it rather than having
# it baked into the verdicts.
AVERAGE_BAND = 0.75

# An absence this unlikely is worth reading loudly. Below it, the absence is
# close to the default and should not carry a reading on its own.
NOTABLE_ABSENCE_PCT = 15.0


def _single_digit(ch: str) -> int:
    v = LETTER_VALUE[ch]
    while v > 9:
        v = sum(int(c) for c in str(v))
    return v


def expected_counts(n_letters: int) -> dict[int, float]:
    """What a name of this length should contain, per number."""
    return {k: NUMBER_SHARE[k] * n_letters for k in range(1, 10)}


def inclusion_table(name: str) -> dict:
    """
    Every number in the name against what the name's length predicts.

    state is one of "absent", "below", "average", "above". "absent" is kept
    separate from "below" deliberately: zero is a different claim from few,
    and it is the only one the karmic lesson tradition recognises.
    """
    ls = letters(name)
    n = len(ls)
    tally = Counter(_single_digit(c) for c in ls)
    exp = expected_counts(n)

    rows = {}
    for k in range(1, 10):
        actual = tally[k]
        diff = actual - exp[k]
        if actual == 0:
            state = "absent"
        elif diff <= -AVERAGE_BAND:
            state = "below"
        elif diff >= AVERAGE_BAND:
            state = "above"
        else:
            state = "average"
        row = {
            "number": k,
            "actual": actual,
            "expected": round(exp[k], 2),
            "difference": round(diff, 2),
            "state": state,
        }
        if actual == 0:
            pct = MISSING_PROBABILITY[k]
            row["absence_probability_pct"] = pct
            row["notable"] = pct < NOTABLE_ABSENCE_PCT
        rows[k] = row

    return {
        "letters": n,
        "tally": {k: tally[k] for k in range(1, 10)},
        "numbers": rows,
        "absent": [k for k in range(1, 10) if tally[k] == 0],
        "notable_absences": [
            k for k in range(1, 10)
            if tally[k] == 0 and MISSING_PROBABILITY[k] < NOTABLE_ABSENCE_PCT
        ],
        "average_band": AVERAGE_BAND,
    }


def compare_inclusion(birth_name: str, current_name: str) -> dict:
    """
    Both names side by side, with the numbers a name change removed or added.

    "removed" is the case this layer exists for: a number carried at birth and
    gone now. See the module docstring on the convention.
    """
    b = inclusion_table(birth_name)
    c = inclusion_table(current_name)
    removed = [k for k in range(1, 10) if b["tally"][k] > 0 and c["tally"][k] == 0]
    gained = [k for k in range(1, 10) if b["tally"][k] == 0 and c["tally"][k] > 0]
    moved = [
        k for k in range(1, 10)
        if b["numbers"][k]["state"] != c["numbers"][k]["state"]
    ]
    return {
        "birth_name": b,
        "current_name": c,
        "removed": removed,
        "gained": gained,
        "state_changed": moved,
        "convention": (
            "The current name is operative and the birth name is substrate. A "
            "number in 'removed' was carried at birth and is absent now, which "
            "is the strongest form of karmic lesson: it was not missing, it "
            "was lost."
        ),
    }


def validate() -> list[str]:
    """Returns a list of problems; empty means the tables are consistent."""
    problems = []
    if set(NUMBER_SHARE) != set(range(1, 10)):
        problems.append("NUMBER_SHARE must cover 1 to 9")
    if set(MISSING_PROBABILITY) != set(range(1, 10)):
        problems.append("MISSING_PROBABILITY must cover 1 to 9")
    total = sum(NUMBER_SHARE.values())
    if not 0.99 <= total <= 1.01:
        problems.append(f"NUMBER_SHARE sums to {total}, expected 1.0")
    for k, p in MISSING_PROBABILITY.items():
        if not 0.0 < p < 100.0:
            problems.append(f"MISSING_PROBABILITY[{k}] = {p} is not a percentage")
    # The skew is the reason the module exists; assert it rather than trust it.
    if NUMBER_SHARE[5] < 4 * NUMBER_SHARE[8]:
        problems.append("expected the 5 to outweigh the 8 roughly five to one")
    if MISSING_PROBABILITY[8] < 50:
        problems.append("a missing 8 should be the majority case")
    return problems
