"""
Numerology layer — pure date arithmetic, no ephemeris.
"""

from datetime import date


def reduce(n: int, keep_masters: bool = True) -> int:
    """Reduce to single digit; keep 11, 22, 33 as master numbers if keep_masters."""
    while n > 9 and not (keep_masters and n in (11, 22, 33)):
        n = sum(int(d) for d in str(n))
    return n


def life_path(birth_date: date) -> int:
    """Classic reduction of month + day + year (each reduced separately)."""
    m = reduce(birth_date.month)
    d = reduce(birth_date.day)
    y = reduce(sum(int(c) for c in str(birth_date.year)))
    return reduce(m + d + y)


def _reference_year(birth_date: date, on_date: date) -> int:
    """
    The personal year runs birthday to birthday: it is calculated from the
    calendar year of the person's MOST RECENT birthday, not the current
    calendar year. E.g. birthday Oct 16 — on July 19 2026 the last birthday
    was Oct 16 2025, so the personal year uses 2025.
    """
    if (on_date.month, on_date.day) >= (birth_date.month, birth_date.day):
        return on_date.year
    return on_date.year - 1


def personal_year(birth_date: date, on_date: date) -> int:
    """Personal year = birth month + birth day + year of last birthday (reduced)."""
    ref = _reference_year(birth_date, on_date)
    m = reduce(birth_date.month)
    d = reduce(birth_date.day)
    y = reduce(sum(int(c) for c in str(ref)))
    return reduce(m + d + y)


def birthday_number(birth_date: date) -> int:
    """
    The day of the month, reduced. Masters are kept, so the 11th, 22nd and
    29th give 11, 22 and 11 rather than 2, 4 and 2.

    A minor number, but a standard one, and the portal's numerology page was
    built expecting it.
    """
    return reduce(birth_date.day)


def _personal_year_sum(birth_date: date, on_date: date) -> int:
    """
    The personal-year total BEFORE reduction, with its components left whole.

    Personal month and personal day are built from this rather than from the
    reduced personal year, because reducing early destroys master numbers
    further down the chain. Birthday Oct 16 in 2026: the components are
    10 + 16 + 10 = 36, which reduces to a 9 personal year. Carried forward
    whole, 36 + 11 (November) = 47 -> 11, a master month. Reduced first,
    9 + 11 = 20 -> 2, and the 11 is gone.
    """
    ref = _reference_year(birth_date, on_date)
    year_digits = sum(int(c) for c in str(ref))
    return birth_date.month + birth_date.day + year_digits


def personal_month(birth_date: date, on_date: date) -> int:
    """Personal month = unreduced personal-year total + calendar month."""
    return reduce(_personal_year_sum(birth_date, on_date) + on_date.month)


def personal_day(birth_date: date, on_date: date) -> int:
    """Personal day = unreduced personal-year total + calendar month + day."""
    return reduce(_personal_year_sum(birth_date, on_date)
                  + on_date.month + on_date.day)


def numerology_report(birth_date: date, today: date = None) -> dict:
    if today is None:
        today = date.today()
    return {
        "life_path": life_path(birth_date),
        "personal_year": personal_year(birth_date, today),
        "personal_month": personal_month(birth_date, today),
        "personal_day": personal_day(birth_date, today),
    }
