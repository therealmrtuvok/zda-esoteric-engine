"""
house rulers: reading a house through its lord.

Why this module exists
----------------------
Most houses in most charts are empty. Nine planets across twelve houses
leaves at least three empty even if none of them share a sign, and real
charts cluster, so six or seven empty houses is ordinary. A reading that
only discusses the occupied houses therefore says nothing about most of a
life, which is a strange way to read a chart.

The classical answer is that a house is never silent, it just speaks through
its lord. The sign on the house gives the ruling planet, and that planet's
own position, house and condition describe how the matters of the empty
house actually operate. A second house with nothing in it, ruled by a Mars
sitting in the tenth, says money and resources are worked out through
career.

What empty actually means
-------------------------
Empty tends toward simpler, not better. One agenda instead of three, so the
area is less contested and often less dramatic. But the condition of the
lord decides whether it runs well, and an empty house with a debilitated
lord is not easy, it is quiet until a dasha or a transit wakes it up. So
this module reports the lord's dignity alongside the emptiness and leaves
the two facts separate rather than collapsing them into a verdict.

Scope and honesty
-----------------
Dignity here is own sign, exaltation, debilitation, or neutral. Moolatrikona
and the finer varga dignities are NOT implemented, and a neutral result
means only "none of those three", not "no further distinction exists". The
exaltation degrees are included because the classical tables give degrees,
not just signs, and proximity to the exact degree matters.

The nodes occupy houses and rule none. Whether a node alone empties a house
is a tradition-dependent call, so both facts are reported: `occupants` lists
everything present and `node_only` flags a house whose sole tenants are
nodes. Nothing here decides that question for the caller.

Longitudes in and out are one zodiac throughout. Pass sidereal positions
with a sidereal ascendant, or tropical with tropical. Mixing them silently
produces a plausible and wrong chart.
"""

from .astrology import SIGNS
from .derived_charts import TRADITIONAL_RULERS

#: The seven classical rulers only. Uranus, Neptune and Pluto rule nothing
#: here: whole-sign house lordship is a traditional technique and the modern
#: rulerships would give two answers for the same house.
RULERS = dict(TRADITIONAL_RULERS)

NODES = ("rahu", "ketu", "true_node", "mean_node", "south_node")

OWN_SIGNS = {
    "Sun": ("Leo",), "Moon": ("Cancer",), "Mars": ("Aries", "Scorpio"),
    "Mercury": ("Gemini", "Virgo"), "Jupiter": ("Sagittarius", "Pisces"),
    "Venus": ("Taurus", "Libra"), "Saturn": ("Capricorn", "Aquarius"),
}

#: (sign, degree) of exact exaltation. Debilitation is the opposite sign at
#: the same degree, which is why only one table is needed.
EXALTATION = {
    "Sun": ("Aries", 10.0), "Moon": ("Taurus", 3.0), "Mars": ("Capricorn", 28.0),
    "Mercury": ("Virgo", 15.0), "Jupiter": ("Cancer", 5.0),
    "Venus": ("Pisces", 27.0), "Saturn": ("Libra", 20.0),
}

_OPPOSITE = {s: SIGNS[(i + 6) % 12] for i, s in enumerate(SIGNS)}


def sign_of(longitude: float) -> str:
    return SIGNS[int(longitude % 360 // 30)]


def whole_sign_house_of(longitude: float, ascendant: float) -> int:
    """1 to 12, counting signs from the one holding the ascendant."""
    asc_index = int(ascendant % 360 // 30)
    return (int(longitude % 360 // 30) - asc_index) % 12 + 1


def dignity(planet: str, longitude: float) -> dict:
    """Own sign, exalted, debilitated or neutral, with distance to exact."""
    sign = sign_of(longitude)
    degree = longitude % 30
    out = {"sign": sign, "degree": round(degree, 3), "state": "neutral",
           "degrees_from_exact": None,
           "own_sign": sign in OWN_SIGNS.get(planet, ())}

    # Exaltation outranks own sign in `state`, but the two are not exclusive:
    # Mercury owns Virgo and exalts there. `own_sign` is reported separately
    # so that fact is never lost to precedence.
    if planet in EXALTATION:
        ex_sign, ex_deg = EXALTATION[planet]
        if sign == ex_sign:
            out["state"] = "exalted"
            out["degrees_from_exact"] = round(abs(degree - ex_deg), 3)
            return out
        if sign == _OPPOSITE[ex_sign]:
            out["state"] = "debilitated"
            out["degrees_from_exact"] = round(abs(degree - ex_deg), 3)
            return out

    if out["own_sign"]:
        out["state"] = "own sign"
    return out


def _title(name: str) -> str:
    return "".join(p.capitalize() for p in name.split("_"))


def house_rulers(ascendant: float, planets: dict) -> list[dict]:
    """
    One entry per house: its sign, its lord, who sits in it, and where the
    lord went.

    `planets` maps lowercase body name to longitude, in the same zodiac as
    `ascendant`. Bodies that rule nothing (the nodes, the outer planets) are
    accepted as occupants and never returned as a lord.
    """
    asc_index = int(ascendant % 360 // 30)

    occupants: dict[int, list[str]] = {h: [] for h in range(1, 13)}
    for name, lon in planets.items():
        occupants[whole_sign_house_of(lon, ascendant)].append(name)
    for h in occupants:
        occupants[h].sort()

    # Lowercase key for each classical ruler, so the lord can be located
    # among the supplied planets whatever the caller named them.
    by_title = {_title(n): n for n in planets}

    out = []
    for house in range(1, 13):
        sign = SIGNS[(asc_index + house - 1) % 12]
        lord = RULERS[sign]
        here = occupants[house]
        entry = {
            "house": house,
            "sign": sign,
            "lord": lord,
            "occupants": here,
            "empty": not here,
            "node_only": bool(here) and all(o in NODES for o in here),
            "lord_house": None,
            "lord_sign": None,
            "lord_dignity": None,
            "lord_retrograde": None,
            "lord_in_own_house": None,
        }
        key = by_title.get(lord)
        if key is not None:
            lon = planets[key]
            entry["lord_house"] = whole_sign_house_of(lon, ascendant)
            entry["lord_sign"] = sign_of(lon)
            entry["lord_dignity"] = dignity(lord, lon)
            entry["lord_in_own_house"] = entry["lord_house"] == house
        out.append(entry)
    return out


def ruler_summary(rulers: list[dict]) -> dict:
    """
    The two facts a reader wants before the detail: which houses are empty,
    and where each empty house's business is actually being conducted.
    """
    empty = [r["house"] for r in rulers if r["empty"]]
    node_only = [r["house"] for r in rulers if r["node_only"]]
    routed: dict[int, list[int]] = {}
    for r in rulers:
        if r["lord_house"] is not None:
            routed.setdefault(r["lord_house"], []).append(r["house"])
    return {
        "empty_houses": empty,
        "node_only_houses": node_only,
        "occupied_houses": [r["house"] for r in rulers if not r["empty"]],
        # house -> the houses whose lord sits there. A house collecting
        # several lords is where a disproportionate amount of the chart's
        # business gets transacted.
        "houses_collecting_lords": {h: sorted(v) for h, v in sorted(routed.items())},
    }
