"""
Divine Triangle layer — name and date arithmetic, no ephemeris.

The four personal numbers of Faith Javane and Dusty Bunker's system, as set
out in Numerology and the Divine Triangle (1979):

    Life Lesson Number      the full birth date          (see numerology.life_path)
    Soul Number             the vowels of the name
    Outer Personality       the consonants of the name
    Path of Destiny         every letter of the name

This module computes numbers only. The interpretations in that book are
under copyright and must not be reproduced here or anywhere in this repo.
Reading copy lives in the platform, written in ZDA's own words.

Two conventions are deliberate and both are tested:

  * Master numbers 11, 22, 33 and 44 are preserved at every step rather than
    reduced. Javane and Bunker treat all four as master numbers.
  * Y counts as a vowel when it is carrying the vowel sound, which this
    module approximates as "Y not preceded by another vowel". So Robyn gives
    a vowel Y, and Maya does not. Pass y_as_vowel=False for the stricter
    convention where Y is always a consonant, which changes the Soul and
    Outer Personality numbers for any name containing one.
"""

from datetime import date

MASTERS = (11, 22, 33, 44)
VOWELS = "AEIOU"

# Pythagorean: A=1..I=9, J=1..R=9, S=1..Z=8.
LETTER_VALUE = {chr(65 + i): (i % 9) + 1 for i in range(26)}


def reduce_master(n: int) -> int:
    """Reduce to a single digit, stopping on any master number."""
    while n > 9 and n not in MASTERS:
        n = sum(int(d) for d in str(n))
    return n


def letters(name: str) -> str:
    """Uppercase A to Z only. Spaces, hyphens and apostrophes are dropped."""
    return "".join(c for c in name.upper() if c.isalpha())


def split_vowels(name: str, y_as_vowel: bool = True) -> tuple[str, str]:
    """(vowels, consonants) for a full name, applying the Y convention."""
    ls = letters(name)
    vowels, consonants = [], []
    for i, c in enumerate(ls):
        if c in VOWELS:
            vowels.append(c)
        elif c == "Y" and y_as_vowel and (i == 0 or ls[i - 1] not in VOWELS):
            vowels.append(c)
        else:
            consonants.append(c)
    return "".join(vowels), "".join(consonants)


def _total(chars: str) -> int:
    return sum(LETTER_VALUE[c] for c in chars)


def soul_number(name: str, y_as_vowel: bool = True) -> int:
    """Javane and Bunker's Soul Number: the vowels. What a person wants."""
    return reduce_master(_total(split_vowels(name, y_as_vowel)[0]))


def outer_personality_number(name: str, y_as_vowel: bool = True) -> int:
    """The consonants. The impression made before anyone knows you."""
    return reduce_master(_total(split_vowels(name, y_as_vowel)[1]))


def path_of_destiny_number(name: str) -> int:
    """Every letter. Elsewhere called the expression or destiny number."""
    return reduce_master(_total(letters(name)))


def karmic_lessons(name: str) -> list[int]:
    """
    Digits 1 to 9 that no letter of the name carries. Read as capacities a
    person has to build deliberately rather than ones they were handed.
    """
    present = {LETTER_VALUE[c] for c in letters(name)}
    return [n for n in range(1, 10) if n not in present]


def letter_tally(name: str) -> dict[int, int]:
    """How many letters carry each digit. The source of the karmic lessons."""
    ls = letters(name)
    return {n: sum(1 for c in ls if LETTER_VALUE[c] == n) for n in range(1, 10)}


def maturity_number(life_lesson: int, path_of_destiny: int) -> int:
    """Life Lesson plus Path of Destiny. What a person grows into later on."""
    return reduce_master(life_lesson + path_of_destiny)


def divine_triangle(name: str, birth: date, y_as_vowel: bool = True) -> dict:
    """The four personal numbers for one name, plus the derived ones."""
    from .numerology import life_path

    ll = life_path(birth)
    pod = path_of_destiny_number(name)
    vowels, consonants = split_vowels(name, y_as_vowel)
    return {
        "name": name,
        "life_lesson": ll,
        "soul": soul_number(name, y_as_vowel),
        "outer_personality": outer_personality_number(name, y_as_vowel),
        "path_of_destiny": pod,
        "maturity": maturity_number(ll, pod),
        "karmic_lessons": karmic_lessons(name),
        "letter_tally": letter_tally(name),
        "vowels": vowels,
        "consonants": consonants,
        "y_as_vowel": y_as_vowel,
    }


def compare_names(birth_name: str, current_name: str, birth: date,
                  y_as_vowel: bool = True) -> dict:
    """
    Both names side by side, for anyone whose name changed: adoption,
    marriage, a chosen name. Javane and Bunker use the birth certificate
    name for the core numbers; many practitioners read the lived name as the
    operative one. This returns both rather than choosing, and lists which
    numbers actually differ.
    """
    a = divine_triangle(birth_name, birth, y_as_vowel)
    b = divine_triangle(current_name, birth, y_as_vowel)
    changed = [k for k in ("soul", "outer_personality", "path_of_destiny",
                           "maturity", "karmic_lessons")
               if a[k] != b[k]]
    return {"birth_name": a, "current_name": b, "changed": changed}
