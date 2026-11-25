"""
asteroids — the small-body layer.

Scope is deliberately closed. There are over a million catalogued asteroids
and names drawn from the whole of mythology, so an open set guarantees that
something will always appear to confirm whatever the reading already assumed.
This module names a fixed set, decided in advance, and offers no way to add
a body at call time.

Two tiers:

  big four     Ceres, Pallas, Juno, Vesta. In use since the 1970s, with a
               real body of published work behind them, and they ship inside
               the bundled seas_18.se1 so they always resolve.
  relational   Eros, Psyche, Sappho, Amor, Valentine, Aphrodite, Lilith.
               Each needs its own downloaded data file (see
               fetch_asteroid_ephe.sh) and may therefore be UNAVAILABLE.

Black Moon Lilith is the lunar apogee, not asteroid 1181. They are different
bodies with different traditions and this module keeps them apart by name.

Interpretation provenance: the relational readings derive from Martha
Lang-Wescott and Demetra George, writing from the 1980s onward. That is a
serious literature and it is also modern. Nothing here is ancient, and the
text in MEANINGS is written for this engine rather than quoted from either.

Orbs are tight on purpose. A small body at 6 degrees is noise; see MAX_ORB.
"""

from dataclasses import dataclass

# Tight by design. Planetary orbs (8 degrees in astrology.ASPECTS) are far
# too wide for bodies this small: at 8 degrees every asteroid aspects
# something and the layer stops carrying information.
MAX_ORB = 3.0
TIGHT_ORB = 1.0

BIG_FOUR = ("ceres", "pallas", "juno", "vesta")
RELATIONAL = ("eros", "psyche", "sappho", "amor", "valentine",
              "aphrodite", "lilith")

# Minor planet numbers. The ephemeris file for asteroid N lives in
# ast<N//1000>/se<NNNNN>s.se1, which is why 433 and 1181 sit in different
# directories.
ASTEROID_NUMBERS = {
    "ceres": 1,
    "pallas": 2,
    "juno": 3,
    "vesta": 4,
    "psyche": 16,
    "sappho": 80,
    "eros": 433,
    "valentine": 447,
    "lilith": 1181,
    "amor": 1221,
    "aphrodite": 1388,
}

ALL_ASTEROIDS = BIG_FOUR + RELATIONAL


@dataclass(frozen=True)
class AsteroidMeaning:
    title: str
    question: str      # the one question this body answers
    gift: str
    shadow: str


MEANINGS = {
    "eros": AsteroidMeaning(
        title="The Charge",
        question="What turns the key?",
        gift="You know what you actually want, which is rarer than it "
             "sounds, and it makes you hard to talk out of things.",
        shadow="Eros reads as compulsion, not preference. The charge is "
               "real and it is not evidence that the thing is viable. "
               "Those are two questions and Eros cannot tell them apart.",
    ),
    "psyche": AsteroidMeaning(
        title="The Soul Bond",
        question="Where does the bond go deeper than liking?",
        gift="Capacity for a connection that survives being seen fully, "
             "and recognition of the same capacity in someone else.",
        shadow="The wound sits in the same place as the gift. Waiting to "
               "be known rather than saying anything, then reading the "
               "silence as proof.",
    ),
    "sappho": AsteroidMeaning(
        title="Chosen Kinship",
        question="What does love look like as friendship?",
        gift="Love that does not need to be romantic to be real. Chosen "
             "family, creative partnership, the friendship that outlasts "
             "the relationship.",
        shadow="Friendship offered as a holding position, hoping it "
               "converts. That is the one version that costs both people.",
    ),
    "amor": AsteroidMeaning(
        title="Without Terms",
        question="Can it be given with no conditions attached?",
        gift="Love that does not keep score and does not need the other "
             "person to earn it first.",
        shadow="No conditions can mean no boundaries. Loving someone who "
               "is not offering anything, and calling the deficit "
               "generosity.",
    ),
    "valentine": AsteroidMeaning(
        title="Devotion",
        question="What does self-giving look like here?",
        gift="Genuine devotion, offered rather than extracted, and a "
             "willingness to show up before being asked.",
        shadow="Devotion that arrives before a decision does, so warm "
               "things get said early and walked back later. At its worst "
               "the martyr, giving in order to be owed.",
    ),
    "aphrodite": AsteroidMeaning(
        title="The Aesthetic",
        question="What does beauty in relating look like to you?",
        gift="A real sense of what makes a connection beautiful, not just "
             "functional, and the ability to make it so.",
        shadow="The aesthetic held above the person. Preferring the shape "
               "of the thing to the actual thing.",
    ),
    "lilith": AsteroidMeaning(
        title="The Refusal",
        question="What will not be domesticated?",
        gift="You will not shrink to be kept. The refusal protects "
               "something that matters.",
        shadow="Refusal as the opening move rather than the last one, so "
               "the armour goes on before anything has been asked.",
    ),
    "juno": AsteroidMeaning(
        title="The Terms",
        question="What do you need in order to stay?",
        gift="Clarity about the terms of commitment, and the self-respect "
             "to hold them.",
        shadow="Terms that harden into a test nobody is told they are "
               "taking, and jealousy when the test is failed.",
    ),
    "ceres": AsteroidMeaning(
        title="The Nourishing",
        question="How do you feed and get fed?",
        gift="Real care, given practically, and an instinct for what "
             "someone actually needs rather than what is impressive.",
        shadow="Care as leverage, or feeding others to avoid being "
               "hungry. Loss and withholding live here too.",
    ),
    "pallas": AsteroidMeaning(
        title="The Strategy",
        question="How do you see the pattern and act on it?",
        gift="Pattern recognition and strategic intelligence. You see the "
             "structure of a situation before it finishes happening.",
        shadow="Seeing it clearly instead of feeling it. Strategy as the "
               "place to hide from the thing being strategised about.",
    ),
    "vesta": AsteroidMeaning(
        title="The Dedication",
        question="What is kept sacred, and what is given up for it?",
        gift="The capacity to commit utterly to the work, and to keep one "
             "thing undefiled by everything else.",
        shadow="Dedication used as a reason to stay unavailable. The "
               "sacred thing becomes the excuse.",
    ),
}


class AsteroidUnavailable(RuntimeError):
    """Raised when a body's ephemeris data file is not installed.

    Deliberately an error rather than a silent omission or a zero longitude:
    a missing asteroid must never be mistaken for one at 0 Aries.
    """


def meaning(name: str) -> AsteroidMeaning:
    key = name.lower()
    if key not in MEANINGS:
        raise KeyError(
            f"{name!r} is not in the closed asteroid set. "
            f"Known: {', '.join(sorted(MEANINGS))}"
        )
    return MEANINGS[key]


def ephemeris_subdirectory(name: str) -> str:
    """Which astN directory holds this body's data file."""
    return f"ast{ASTEROID_NUMBERS[name.lower()] // 1000}"


def ephemeris_filename(name: str) -> str:
    return f"se{ASTEROID_NUMBERS[name.lower()]:05d}s.se1"


def asteroid_positions(jd: float, names=None) -> dict:
    """Longitudes for the named asteroids (default: the whole closed set).

    Bodies whose data file is missing are reported in the "unavailable" key
    rather than dropped, so a caller can tell "not installed" apart from
    "not requested".
    """
    from .ephemeris_core import calc_minor_planet, MinorPlanetUnavailable

    requested = tuple(names) if names else ALL_ASTEROIDS
    found, missing = {}, []
    for name in requested:
        key = name.lower()
        if key not in ASTEROID_NUMBERS:
            raise KeyError(f"{name!r} is not in the closed asteroid set")
        try:
            found[key] = calc_minor_planet(jd, ASTEROID_NUMBERS[key])
        except MinorPlanetUnavailable:
            missing.append(key)
    return {"positions": found, "unavailable": missing}


def asteroid_aspects(jd: float, targets: dict, names=None,
                     max_orb: float = MAX_ORB) -> list[dict]:
    """Aspects from each available asteroid to a dict of {label: longitude}.

    Orb defaults to MAX_ORB (3 deg), not the wider planetary orbs. Pass a
    tighter value for a short list.
    """
    from .astrology import ASPECTS

    out = []
    data = asteroid_positions(jd, names)
    for name, body in data["positions"].items():
        for label, target_lon in targets.items():
            sep = abs(body.longitude - target_lon) % 360
            if sep > 180:
                sep = 360 - sep
            for aspect_name, exact, _planet_orb in ASPECTS:
                orb = abs(sep - exact)
                if orb <= max_orb:
                    out.append({
                        "asteroid": name,
                        "target": label,
                        "aspect": aspect_name,
                        "orb": round(orb, 2),
                        "tight": orb <= TIGHT_ORB,
                    })
    out.sort(key=lambda a: a["orb"])
    return out
