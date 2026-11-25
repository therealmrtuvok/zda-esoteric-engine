"""
synastry — comparing two charts, with orb discipline that depends on WHAT is
being compared.

Why this module exists
----------------------
A single flat orb across every body produces wrong readings in both
directions, and the failure is asymmetric:

  Too wide for small bodies. With over a million catalogued asteroids, an
  8 degree orb means some asteroid always aspects something. src/asteroids.py
  caps those at 3 degrees for exactly this reason.

  Too narrow for the luminaries and angles. A Sun-Moon conjunction at 7
  degrees is the most cited partnership contact in the technique. A Venus on
  the Descendant at 7 degrees is the second. Discard those as noise and a
  chart loaded with partnership signatures reads as having none.

This module therefore sets the orb from the PAIR of bodies involved, taking
the tighter of the two allowances, and separately names the classic
partnership contacts so that a wide-but-canonical aspect is reported rather
than filtered away.

It also includes the ANGLES. Overlaying only planets into houses misses the
single most direct partnership statement available: one person's Ascendant
falling in the other's seventh house. Angles are points, not bodies, and a
comparison that drops them is incomplete.

Both of those were live defects, found by a reader who knew their own chart
better than the filter did. See ARCHITECTURE.md.
"""

from dataclasses import dataclass

from .astrology import ASPECTS, ASPECT_SYMBOLS, SIGNS, whole_sign_house

# Orb allowance per body class. The allowance for a PAIR is the tighter of
# the two, so Sun-to-Eros gets the asteroid's 3 degrees, not the Sun's 8.
LUMINARIES = ("sun", "moon")
ANGLES = ("asc", "mc", "dsc", "ic")
PERSONAL = ("mercury", "venus", "mars")
SOCIAL = ("jupiter", "saturn")
OUTER = ("uranus", "neptune", "pluto", "chiron", "true_node")
SMALL_BODIES = ("ceres", "pallas", "juno", "vesta", "eros", "psyche",
                "sappho", "amor", "valentine", "aphrodite", "lilith")

ORB_ALLOWANCE = {
    **{name: 8.0 for name in LUMINARIES},
    **{name: 8.0 for name in ANGLES},
    **{name: 7.0 for name in PERSONAL},
    **{name: 6.0 for name in SOCIAL},
    **{name: 5.0 for name in OUTER},
    **{name: 3.0 for name in SMALL_BODIES},
}

DEFAULT_ALLOWANCE = 5.0

# The contacts a practitioner would name on sight, each as
# (body_a, aspect, body_b, label). Reported whenever they form inside the
# pair's orb, and never filtered out for being wide.
# Two rules hold this table together, and both were broken before.
#
# BOTH DIRECTIONS. Every entry between two different bodies needs its mirror,
# because `a` is person A's body and `b` is person B's. Without the mirror the
# signature depends on argument order: B's Venus exactly on A's Descendant
# returned no signatures at all while the reverse returned it, which is the
# same defect as overlaying only planets and missing the mutual seventh.
#
# ONE FORM PER FACT. The Descendant is always the Ascendant plus 180, so
# "Venus conjunct the Descendant" and "Venus opposite the Ascendant" are one
# fact with one orb, and listing both made every axis signature appear twice.
# The axis is therefore named once, in the form a practitioner would say out
# loud, and the opposite-point restatement is left out.
PARTNERSHIP_SIGNATURES = (
    ("sun", "Conjunction", "moon", "Sun-Moon conjunction"),
    ("moon", "Conjunction", "sun", "Sun-Moon conjunction"),
    ("sun", "Opposition", "moon", "Sun-Moon opposition"),
    ("moon", "Opposition", "sun", "Sun-Moon opposition"),
    # Named as the Descendant conjunction, not the Ascendant opposition.
    ("venus", "Conjunction", "dsc", "Venus on the Descendant"),
    ("dsc", "Conjunction", "venus", "Venus on the Descendant"),
    ("moon", "Conjunction", "asc", "Moon on the Ascendant"),
    ("asc", "Conjunction", "moon", "Moon on the Ascendant"),
    # Symmetric in itself, so it needs no mirror. This single entry also
    # covers one Ascendant falling on the other Descendant, which is the
    # same geometry and used to be listed again under its own name.
    ("asc", "Opposition", "asc", "Ascendant axis shared"),
    ("venus", "Conjunction", "mars", "Venus-Mars conjunction"),
    ("mars", "Conjunction", "venus", "Venus-Mars conjunction"),
    ("venus", "Opposition", "mars", "Venus-Mars opposition"),
    ("mars", "Opposition", "venus", "Venus-Mars opposition"),
    ("venus", "Trine", "venus", "Venus trine Venus"),
    ("moon", "Trine", "moon", "Moon trine Moon"),
    ("moon", "Conjunction", "moon", "Moon conjunct Moon"),
    ("sun", "Conjunction", "venus", "Sun-Venus conjunction"),
    ("venus", "Conjunction", "sun", "Sun-Venus conjunction"),
    ("sun", "Conjunction", "asc", "Sun on the Ascendant"),
    ("asc", "Conjunction", "sun", "Sun on the Ascendant"),
    ("juno", "Conjunction", "sun", "Juno on the Sun"),
    ("sun", "Conjunction", "juno", "Juno on the Sun"),
    ("juno", "Conjunction", "moon", "Juno on the Moon"),
    ("moon", "Conjunction", "juno", "Juno on the Moon"),
    ("juno", "Conjunction", "asc", "Juno on the Ascendant"),
    ("asc", "Conjunction", "juno", "Juno on the Ascendant"),
)

_SIGNATURE_LOOKUP = {(a, asp, b): label
                     for a, asp, b, label in PARTNERSHIP_SIGNATURES}


@dataclass(frozen=True)
class Contact:
    a: str              # body belonging to person A
    b: str              # body belonging to person B
    aspect: str
    symbol: str
    orb: float
    allowance: float
    signature: str | None = None

    @property
    def is_signature(self) -> bool:
        return self.signature is not None


def pair_allowance(body_a: str, body_b: str) -> float:
    """Orb for a pair: the tighter of the two bodies' allowances.

    Taking the tighter end is what keeps a small body from borrowing the
    Sun's generous orb while still letting two luminaries use theirs.
    """
    return min(ORB_ALLOWANCE.get(body_a, DEFAULT_ALLOWANCE),
               ORB_ALLOWANCE.get(body_b, DEFAULT_ALLOWANCE))


def _separation(a: float, b: float) -> float:
    d = abs(a - b) % 360
    return 360 - d if d > 180 else d


def chart_points(chart) -> dict:
    """Planets plus all four angles, keyed for comparison.

    The Descendant and IC are derived rather than stored, and both are
    included because a partnership reading without the Descendant is missing
    the point it is most about.
    """
    points = {name: body.longitude for name, body in chart.planets.items()}
    points["asc"] = chart.ascendant
    points["mc"] = chart.mc
    points["dsc"] = (chart.ascendant + 180) % 360
    points["ic"] = (chart.mc + 180) % 360
    return points


def contacts(points_a: dict, points_b: dict) -> list[Contact]:
    """Every cross-chart aspect inside its pair's orb, tightest first."""
    out = []
    for name_a, lon_a in points_a.items():
        for name_b, lon_b in points_b.items():
            allowance = pair_allowance(name_a, name_b)
            sep = _separation(lon_a, lon_b)
            for aspect_name, exact, aspect_orb in ASPECTS:
                orb = abs(sep - exact)
                # The aspect's own orb caps the pair's: a quincunx stays
                # narrow even between two luminaries.
                limit = min(allowance, aspect_orb)
                if orb <= limit:
                    out.append(Contact(
                        a=name_a, b=name_b,
                        aspect=aspect_name,
                        symbol=ASPECT_SYMBOLS[aspect_name],
                        orb=round(orb, 2),
                        allowance=limit,
                        signature=_SIGNATURE_LOOKUP.get(
                            (name_a, aspect_name, name_b)),
                    ))
                    break
    out.sort(key=lambda c: c.orb)
    return out


def signatures(points_a: dict, points_b: dict) -> list[Contact]:
    """Only the named classic partnership contacts, tightest first.

    Separate from contacts() so a wide Sun-Moon conjunction cannot be lost
    in a long list sorted by orb.
    """
    return [c for c in contacts(points_a, points_b) if c.is_signature]


def house_overlay(points: dict, other_ascendant: float) -> dict:
    """Which of the other person's whole-sign houses each point falls in.

    Angles are included: one person's Ascendant in the other's seventh house
    is a direct partnership statement and dropping it was a real defect.
    """
    return {name: whole_sign_house(lon, other_ascendant)
            for name, lon in points.items()}


def mutual_seventh(chart_a, chart_b) -> dict:
    """Does each person's Ascendant fall in the other's seventh house?

    Mutual placement is markedly rarer than one-directional and happens when
    the two ascendants sit in opposing signs, so it is worth reporting as its
    own finding rather than leaving a reader to spot it in an overlay table.
    """
    a_in_b = whole_sign_house(chart_a.ascendant, chart_b.ascendant)
    b_in_a = whole_sign_house(chart_b.ascendant, chart_a.ascendant)
    return {
        "a_ascendant_in_b_house": a_in_b,
        "b_ascendant_in_a_house": b_in_a,
        "mutual_seventh": a_in_b == 7 and b_in_a == 7,
        # `% 360` before the division. Without it an ascendant of exactly
        # 360.0 raised IndexError, and a slightly negative one indexed
        # backwards from the end and returned Pisces, which is worse: a
        # wrong sign that looks like an answer.
        "a_ascendant_sign": SIGNS[int(chart_a.ascendant % 360 // 30)],
        "b_ascendant_sign": SIGNS[int(chart_b.ascendant % 360 // 30)],
    }


def synastry_report(chart_a, chart_b) -> dict:
    """Full comparison: signatures first, then everything else."""
    pa, pb = chart_points(chart_a), chart_points(chart_b)
    all_contacts = contacts(pa, pb)
    return {
        "signatures": [
            {"a": c.a, "b": c.b, "aspect": c.aspect, "orb": c.orb,
             "label": c.signature}
            for c in all_contacts if c.is_signature
        ],
        "contacts": [
            {"a": c.a, "b": c.b, "aspect": c.aspect, "symbol": c.symbol,
             "orb": c.orb, "allowance": c.allowance}
            for c in all_contacts
        ],
        "angles": mutual_seventh(chart_a, chart_b),
        "a_in_b_houses": house_overlay(pa, chart_b.ascendant),
        "b_in_a_houses": house_overlay(pb, chart_a.ascendant),
    }


# ---------------------------------------------------------------------------
# Unknown birth time: only what held all day.
#
# With no birth time, the honest comparison is not the noon comparison. It is
# the set of contacts that hold for EVERY moment the person could have been
# born in, which is the only thing that can be stated without inventing a
# time. Anything else is reported as absent, not as weak.
#
# Each point therefore enters as an interval of longitude rather than a
# value: a zero-width interval when the time is known, and the arc the body
# covers across the birth day when it is not. An aspect is reported only if
# it holds across the whole interval.
#
# This makes the angles fall out on their own rather than needing a special
# case. The Ascendant covers all 360 degrees in a day, so no contact to it
# can hold all day, and no whole-sign house overlay read off it can either.
# The Moon covers about 13 degrees, so some of its contacts survive and some
# do not, decided per contact instead of by a blanket rule. That is the
# difference between "we cannot say" and "we are guessing".
#
# Intervals are UNWRAPPED: a Moon crossing 0 Aries is (355, 368), not
# (355, 8). Keeping them unwrapped is what makes the containment tests below
# plain inequalities.
# ---------------------------------------------------------------------------


def _ang_dist(a: float, b: float) -> float:
    """Shortest angular distance between two longitudes, 0 to 180."""
    d = abs(a - b) % 360
    return 360 - d if d > 180 else d


def _arc_contains(lo: float, hi: float, angle: float) -> bool:
    """Does the arc from lo up to hi (unwrapped) pass through `angle`?"""
    if hi - lo >= 360:
        return True
    offset = (angle - lo) % 360
    return offset <= (hi - lo)


def _interval_within(lo: float, hi: float, centre: float, half: float) -> bool:
    """
    Is every longitude in [lo, hi] within `half` degrees of `centre`?

    Angular distance to a fixed centre is unimodal around the circle: zero at
    the centre, 180 at the point opposite. So on an interval shorter than a
    full turn the maximum sits at an endpoint, unless the interval sweeps
    through the opposite point, where it reaches 180.
    """
    if hi - lo >= 360:
        return half >= 180
    if _arc_contains(lo, hi, centre + 180):
        return half >= 180
    return _ang_dist(lo, centre) <= half and _ang_dist(hi, centre) <= half


def _orb_span(lo: float, hi: float, centre: float) -> tuple[float, float]:
    """Smallest and largest angular distance from [lo, hi] to `centre`."""
    ends = (_ang_dist(lo, centre), _ang_dist(hi, centre))
    widest = 180.0 if _arc_contains(lo, hi, centre + 180) else max(ends)
    tightest = 0.0 if _arc_contains(lo, hi, centre) else min(ends)
    return tightest, widest


def stable_contacts(ranges_a: dict, ranges_b: dict) -> list[dict]:
    """
    Cross-chart aspects that hold for every moment in both ranges.

    `ranges_a` and `ranges_b` map body name to an unwrapped (low, high)
    longitude interval. A known birth time gives (lon, lon).

    The orb is reported as a span rather than a number, because with a time
    unknown there is no single orb: the contact is somewhere in that range
    and saying which would be the same invention as using noon.
    """
    out = []
    for name_a, (a_lo, a_hi) in ranges_a.items():
        for name_b, (b_lo, b_hi) in ranges_b.items():
            allowance = pair_allowance(name_a, name_b)
            # Difference lon_a - lon_b across both intervals independently.
            d_lo, d_hi = a_lo - b_hi, a_hi - b_lo
            for aspect_name, exact, aspect_orb in ASPECTS:
                limit = min(allowance, aspect_orb)
                # An aspect of separation `exact` is satisfied by a signed
                # difference of +exact or -exact, so both are tried.
                for centre in (exact, -exact):
                    if _interval_within(d_lo, d_hi, centre, limit):
                        tight, wide = _orb_span(d_lo, d_hi, centre)
                        out.append({
                            "a": name_a, "b": name_b,
                            "aspect": aspect_name,
                            "symbol": ASPECT_SYMBOLS[aspect_name],
                            "orb_min": round(tight, 2),
                            "orb_max": round(wide, 2),
                            "allowance": limit,
                            "signature": _SIGNATURE_LOOKUP.get(
                                (name_a, aspect_name, name_b)),
                        })
                        break
                else:
                    continue
                break
    out.sort(key=lambda c: (c["orb_max"], c["a"], c["b"]))
    return out


def stable_house_overlay(ranges: dict, other_asc: tuple[float, float]) -> dict:
    """
    Whole-sign house for each point, kept only where it is the same house for
    every moment in both ranges.

    Returns only the points that have one answer all day. A point that could
    be in the sixth or the seventh is left out entirely rather than given the
    house it happens to hold at noon, because sixth and seventh are not a
    near miss of each other.
    """
    asc_lo, asc_hi = other_asc
    out = {}
    for name, (lo, hi) in ranges.items():
        d_lo, d_hi = lo - asc_hi, hi - asc_lo
        if d_hi - d_lo >= 30:
            continue
        first = int(d_lo % 360 // 30)
        # Constant only if the whole interval sits in one 30 degree bucket.
        if int(d_hi % 360 // 30) == first and (d_hi - d_lo) < 30:
            # Guard the wrap: the two ends can land in the same bucket index
            # a full turn apart.
            if _arc_contains(d_lo, d_hi, (first + 1) * 30):
                continue
            out[name] = first + 1
    return out
