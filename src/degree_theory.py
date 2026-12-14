"""
degree theory layer — consumes astrology, never imports swisseph.

Each whole degree number within a sign is itself read as a zodiac sign,
cycling Aries through Pisces two and a half times across the 30 degrees:

    1 Aries   2 Taurus  ...  12 Pisces
    13 Aries  14 Taurus ...  24 Pisces
    25 Aries  26 Taurus ...  29 Leo

The third pass is short because a sign has no 30th whole degree.

So a planet at Libra 22 is read as Libra expressed through a Capricorn
degree. The sign is the what, the degree sign is the how.

Degree 0 is treated as its own case rather than folded into 12. A planet
at 0 of any sign has not yet accumulated a degree number, so it carries
the raw, unqualified tone of its sign. Degree 29 is the anaretic degree,
the last full degree before a sign change.
"""

from .astrology import SIGNS, longitude_to_sign_degree

# Traditional rulers. The engine default, so the degree ruler stays inside the
# same system as the profection and time lord work elsewhere.
TRADITIONAL_RULERS = {
    "Aries": "Mars",        "Taurus": "Venus",     "Gemini": "Mercury",
    "Cancer": "Moon",       "Leo": "Sun",          "Virgo": "Mercury",
    "Libra": "Venus",       "Scorpio": "Mars",     "Sagittarius": "Jupiter",
    "Capricorn": "Saturn",  "Aquarius": "Saturn",  "Pisces": "Jupiter",
}

# Modern rulers. The widely circulated degree theory tables use these three
# outer planet rulerships, so a profile carries both and the caller picks.
# Only Scorpio, Aquarius and Pisces differ.
MODERN_RULERS = {
    **TRADITIONAL_RULERS,
    "Scorpio": "Pluto", "Aquarius": "Uranus", "Pisces": "Neptune",
}

RULER_SYSTEMS = {"traditional": TRADITIONAL_RULERS, "modern": MODERN_RULERS}

# Accepted values for the `rulers` argument. "both" is not a table of its own.
# It keeps the traditional ruler as the primary reading and asks for both
# overlays to be spelled out wherever the two systems disagree, which is only
# ever a Scorpio, Aquarius or Pisces degree: degrees 8, 11, 12, 20, 23 and 24.
RULER_CHOICES = ("traditional", "modern", "both")


def ruler_overlays(sign: str | None) -> list[dict]:
    """
    Both rulership readings for a sign, as a list. One entry when the two
    systems agree, two when they diverge, traditional first. Returns an empty
    list for None, which is the 0 degree case.
    """
    if sign is None:
        return []
    trad = TRADITIONAL_RULERS[sign]
    modern = MODERN_RULERS[sign]
    if trad == modern:
        return [{"system": "both", "ruler": trad}]
    return [{"system": "traditional", "ruler": trad},
            {"system": "modern", "ruler": modern}]


def rulers_diverge(sign: str | None) -> bool:
    """True when traditional and modern rulership disagree for this sign."""
    if sign is None:
        return False
    return TRADITIONAL_RULERS[sign] != MODERN_RULERS[sign]

ELEMENTS = {
    "Aries": "Fire",   "Leo": "Fire",      "Sagittarius": "Fire",
    "Taurus": "Earth", "Virgo": "Earth",   "Capricorn": "Earth",
    "Gemini": "Air",   "Libra": "Air",     "Aquarius": "Air",
    "Cancer": "Water", "Scorpio": "Water", "Pisces": "Water",
}

MODALITIES = {
    "Aries": "Cardinal",  "Cancer": "Cardinal", "Libra": "Cardinal", "Capricorn": "Cardinal",
    "Taurus": "Fixed",    "Leo": "Fixed",       "Scorpio": "Fixed",  "Aquarius": "Fixed",
    "Gemini": "Mutable",  "Virgo": "Mutable",   "Sagittarius": "Mutable", "Pisces": "Mutable",
}

# Which pass through the zodiac a degree belongs to. The received reading is
# that the first pass is the most instinctive and the third the most worked,
# the same degree sign arriving with more self-awareness each time round.
PASS_LABELS = {
    1: "first pass, instinctive",
    2: "second pass, deliberate",
    3: "third pass, distilled",
}


def degree_number(lon: float) -> int:
    """Whole degree within the sign, 0 to 29."""
    _sign, deg = longitude_to_sign_degree(lon)
    return int(deg)


def degree_sign(lon: float) -> str | None:
    """
    Sign that the degree number maps to. Returns None at 0 degrees, which
    carries no degree number and so no secondary sign.
    """
    n = degree_number(lon)
    if n == 0:
        return None
    return SIGNS[(n - 1) % 12]


def degree_pass(lon: float) -> int | None:
    """Which time round the zodiac this degree number falls on, 1 to 3."""
    n = degree_number(lon)
    if n == 0:
        return None
    return (n - 1) // 12 + 1


# Classical element pairings. Fire and Air feed each other, as do Earth and
# Water. Any other pairing of different elements pulls in different
# directions. Used only to describe how a degree sign sits with its sign.
COMPLEMENTARY_ELEMENTS = {frozenset({"Fire", "Air"}), frozenset({"Earth", "Water"})}


def element_relationship(a: str, b: str) -> str:
    """'same', 'complementary' or 'contrasting'."""
    if a == b:
        return "same"
    return "complementary" if frozenset({a, b}) in COMPLEMENTARY_ELEMENTS else "contrasting"


def degree_profile(lon: float, rulers: str = "traditional") -> dict:
    """
    Full degree theory reading for one ecliptic longitude.

    rulers: which rulership set fills `degree_ruler` and `sign_ruler`,
    "traditional" (default), "modern", or "both". Both are always reported in
    `degree_ruler_traditional` and `degree_ruler_modern`, so switching the
    system never loses the other reading. "both" keeps traditional as the
    primary reading and marks the profile so a report renders the two
    overlays side by side wherever they diverge.
    """
    if rulers not in RULER_CHOICES:
        raise ValueError(f"rulers must be one of {sorted(RULER_CHOICES)}, got {rulers!r}")
    table = RULER_SYSTEMS["modern" if rulers == "modern" else "traditional"]
    sign, deg = longitude_to_sign_degree(lon)
    n = int(deg)
    dsign = degree_sign(lon)

    profile = {
        "sign": sign,
        "degree": n,
        "degree_exact": round(deg, 4),
        "degree_sign": dsign,
        "degree_ruler": table[dsign] if dsign else None,
        "degree_ruler_traditional": TRADITIONAL_RULERS[dsign] if dsign else None,
        "degree_ruler_modern": MODERN_RULERS[dsign] if dsign else None,
        "ruler_system": rulers,
        "degree_ruler_overlays": ruler_overlays(dsign),
        "degree_rulers_diverge": rulers_diverge(dsign),
        "degree_element": ELEMENTS[dsign] if dsign else None,
        "degree_modality": MODALITIES[dsign] if dsign else None,
        "pass": degree_pass(lon),
        "pass_label": PASS_LABELS.get(degree_pass(lon)),
        # Where the degree falls within its pass: 1 is the Aries degree of
        # that pass, 12 the Pisces degree. The pass runs from
        # pass_range[0] to pass_range[1] whole degrees; the third pass is
        # short, 25 to 29, because a sign has no 30th whole degree.
        "position_in_pass": (n - 1) % 12 + 1 if dsign else None,
        "pass_range": ([(degree_pass(lon) - 1) * 12 + 1, min(degree_pass(lon) * 12, 29)]
                       if dsign else None),
        "sign_element": ELEMENTS[sign],
        "sign_modality": MODALITIES[sign],
        "element_relationship": element_relationship(ELEMENTS[sign], ELEMENTS[dsign]) if dsign else None,
        "modality_relationship": ("same" if MODALITIES[sign] == MODALITIES[dsign] else "different") if dsign else None,
        "sign_ruler": table[sign],
        "sign_ruler_traditional": TRADITIONAL_RULERS[sign],
        "sign_ruler_modern": MODERN_RULERS[sign],
        "sign_ruler_overlays": ruler_overlays(sign),
        "sign_rulers_diverge": rulers_diverge(sign),
        "is_zero": n == 0,
        "is_anaretic": n == 29,
        "same_sign": dsign == sign,
        "notes": [],
    }

    if profile["is_zero"]:
        profile["notes"].append(
            "0 degrees. No degree number, so the sign arrives raw and unqualified. "
            "Beginner energy in the honest sense, not the dismissive one."
        )
    if profile["is_anaretic"]:
        profile["notes"].append(
            "29 degrees, the anaretic degree. Last full degree of the sign, "
            "carrying urgency and the sense of a lesson being completed."
        )
    if rulers == "both" and profile["degree_rulers_diverge"]:
        profile["notes"].append(
            f"The {dsign} degree rules differently in the two systems. "
            f"Traditionally it answers to {TRADITIONAL_RULERS[dsign]}, in the modern "
            f"set to {MODERN_RULERS[dsign]}. Read both: the traditional ruler shows "
            "how the degree behaves, the modern one shows what it is reaching for."
        )
    if rulers == "both" and profile["sign_rulers_diverge"]:
        profile["notes"].append(
            f"{sign} itself rules differently in the two systems, "
            f"{TRADITIONAL_RULERS[sign]} traditionally and {MODERN_RULERS[sign]} in the "
            "modern set, so the whole placement carries both overlays."
        )
    if profile["same_sign"]:
        profile["notes"].append(
            f"Degree sign matches the sign. {sign} doubled, with nothing "
            "diluting or redirecting it."
        )
    if dsign and ELEMENTS[dsign] == ELEMENTS[sign] and not profile["same_sign"]:
        profile["notes"].append(
            f"Sign and degree sign share the {ELEMENTS[sign]} element, so the "
            "degree reinforces rather than complicates."
        )
    if dsign and profile["element_relationship"] == "complementary":
        profile["notes"].append(
            f"{ELEMENTS[sign]} and {ELEMENTS[dsign]} are complementary elements, so the "
            "degree supports what the sign is after, from a different angle."
        )
    if dsign and profile["element_relationship"] == "contrasting":
        profile["notes"].append(
            f"{ELEMENTS[sign]} expressed through {ELEMENTS[dsign]} is a contrasting pairing. "
            "The degree asks the placement to operate in a way its sign does not do "
            "by nature. That is friction to work with, not a flaw."
        )
    if dsign and MODALITIES[dsign] == MODALITIES[sign] and not profile["same_sign"]:
        profile["notes"].append(
            f"Sign and degree sign are both {MODALITIES[sign]}, doubling the "
            "way this placement starts, holds or adapts."
        )

    return profile


def chart_degree_theory(chart, include_angles: bool = True,
                        rulers: str = "traditional") -> dict:
    """
    Degree theory for every planet in a ChartData, plus the angles.
    Returns name -> profile.
    """
    out = {}
    for name, planet in chart.planets.items():
        out[name] = degree_profile(planet.longitude, rulers=rulers)
    if include_angles:
        out["Ascendant"] = degree_profile(chart.ascendant, rulers=rulers)
        out["Midheaven"] = degree_profile(chart.mc, rulers=rulers)
    return out


def format_degree_line(name: str, profile: dict) -> str:
    """
    One line summary, for reports and the calendar. When the profile was
    built with rulers="both" and the two systems disagree, both are named.
    """
    sign = profile["sign"]
    n = profile["degree"]
    dsign = profile["degree_sign"]
    if dsign is None:
        return f"{name}: {sign} {n}, no degree sign"
    if profile.get("ruler_system") == "both" and profile.get("degree_rulers_diverge"):
        trad = profile["degree_ruler_traditional"]
        modern = profile["degree_ruler_modern"]
        return (f"{name}: {sign} {n}, {dsign} degree, ruled by {trad} "
                f"traditionally and {modern} in the modern set")
    return (
        f"{name}: {sign} {n}, {dsign} degree, ruled by {profile['degree_ruler']}"
    )
