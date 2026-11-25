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
PARTNERSHIP_SIGNATURES = (
    ("sun", "Conjunction", "moon", "Sun-Moon conjunction"),
    ("moon", "Conjunction", "sun", "Sun-Moon conjunction"),
    ("sun", "Opposition", "moon", "Sun-Moon opposition"),
    ("moon", "Opposition", "sun", "Sun-Moon opposition"),
    ("venus", "Conjunction", "dsc", "Venus on the Descendant"),
    ("venus", "Opposition", "asc", "Venus on the Descendant"),
    ("moon", "Conjunction", "asc", "Moon on the Ascendant"),
    ("asc", "Conjunction", "moon", "Moon on the Ascendant"),
    ("asc", "Opposition", "asc", "Ascendant axis shared"),
    ("asc", "Conjunction", "dsc", "Ascendant on the Descendant"),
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
    ("juno", "Conjunction", "moon", "Juno on the Moon"),
    ("juno", "Conjunction", "asc", "Juno on the Ascendant"),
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
        "a_ascendant_sign": SIGNS[int(chart_a.ascendant // 30)],
        "b_ascendant_sign": SIGNS[int(chart_b.ascendant // 30)],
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
