"""
degree theory layer — consumes astrology, never imports swisseph.

Each whole degree number within a sign is itself read as a zodiac sign,
cycling Aries through Pisces two and a half times across the 30 degrees:

    1 Aries   2 Taurus  ...  12 Pisces
    13 Aries  14 Taurus ...  24 Pisces
    25 Aries  26 Taurus ...  30 Virgo

So a planet at Libra 22 is read as Libra expressed through a Capricorn
degree. The sign is the what, the degree sign is the how.

Degree 0 is treated as its own case rather than folded into 12. A planet
at 0 of any sign has not yet accumulated a degree number, so it carries
the raw, unqualified tone of its sign. Degree 29 is the anaretic degree,
the last full degree before a sign change.
"""

from .astrology import SIGNS, longitude_to_sign_degree

# Traditional rulers. Used deliberately in place of modern rulerships so the
# degree ruler stays inside the same system as the profection and time lord
# work elsewhere in the engine.
TRADITIONAL_RULERS = {
    "Aries": "Mars",        "Taurus": "Venus",     "Gemini": "Mercury",
    "Cancer": "Moon",       "Leo": "Sun",          "Virgo": "Mercury",
    "Libra": "Venus",       "Scorpio": "Mars",     "Sagittarius": "Jupiter",
    "Capricorn": "Saturn",  "Aquarius": "Saturn",  "Pisces": "Jupiter",
}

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


def degree_profile(lon: float) -> dict:
    """Full degree theory reading for one ecliptic longitude."""
    sign, deg = longitude_to_sign_degree(lon)
    n = int(deg)
    dsign = degree_sign(lon)

    profile = {
        "sign": sign,
        "degree": n,
        "degree_exact": round(deg, 4),
        "degree_sign": dsign,
        "degree_ruler": TRADITIONAL_RULERS[dsign] if dsign else None,
        "degree_element": ELEMENTS[dsign] if dsign else None,
        "degree_modality": MODALITIES[dsign] if dsign else None,
        "pass": degree_pass(lon),
        "pass_label": PASS_LABELS.get(degree_pass(lon)),
        "sign_ruler": TRADITIONAL_RULERS[sign],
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
    if dsign and MODALITIES[dsign] == MODALITIES[sign] and not profile["same_sign"]:
        profile["notes"].append(
            f"Sign and degree sign are both {MODALITIES[sign]}, doubling the "
            "way this placement starts, holds or adapts."
        )

    return profile


def chart_degree_theory(chart, include_angles: bool = True) -> dict:
    """
    Degree theory for every planet in a ChartData, plus the angles.
    Returns name -> profile.
    """
    out = {}
    for name, planet in chart.planets.items():
        out[name] = degree_profile(planet.longitude)
    if include_angles:
        out["Ascendant"] = degree_profile(chart.ascendant)
        out["Midheaven"] = degree_profile(chart.mc)
    return out


def format_degree_line(name: str, profile: dict) -> str:
    """One line summary, for reports and the calendar."""
    sign = profile["sign"]
    n = profile["degree"]
    dsign = profile["degree_sign"]
    if dsign is None:
        return f"{name}: {sign} {n}, no degree sign"
    return (
        f"{name}: {sign} {n}, {dsign} degree, ruled by {profile['degree_ruler']}"
    )
