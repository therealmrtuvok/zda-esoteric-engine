"""
ashtakoota — the traditional Vedic compatibility score, out of 36 points.

Eight factors ("kutas"), each worth a different maximum, totalling 36:

    varna         1   social/elemental temperament
    vashya        2   relative dominance
    tara          3   mutual star auspiciousness
    yoni          4   physical and sexual compatibility
    graha_maitri  5   friendship between the Moon-sign lords
    gana          6   temperament class
    bhakoot       7   Moon-sign relationship
    nadi          8   ayurvedic constitution

Everything is computed from the two SIDEREAL Moon positions. Nothing else in
the chart is used, which is the system's great limitation as well as the
reason it is quick.

What this module is honest about
-------------------------------
Ashtakoota is a real classical system with real internal logic, and it is
also a SCREENING tool developed for arranged marriage. A low score is a
statement about eight specific factors, not a verdict on a relationship, and
practitioners differ enormously in how much weight they give it.

Three things a reader should know before taking a number seriously:

1. Sources disagree on several of the matrices. Where they do, this module
   names the convention it follows and flags the kuta in `source_variance`
   rather than presenting one tradition's table as settled fact. The
   variance is real and it moves scores by a few points.

2. The yoni middle ground is NOT invented here. Every source agrees on the
   poles: same animal scores 4, a classical enemy pair scores 0. The 14x14
   gradation between those poles varies so widely between texts that filling
   it in would mean fabricating data, so this module returns the neutral
   value and says so. See YONI_NEUTRAL.

3. Cancellation rules (dosha parihara) are NOT implemented. Classically a
   bhakoot or nadi dosha can be cancelled under specific conditions, which
   can lift a failing score into an acceptable one. Any score here is
   therefore a floor, not a final reading.

4. Several kutas are directionally asymmetric in the tradition, scoring
   differently depending on which partner holds which value. Varna and tara
   are asymmetric here. Gana and vashya have asymmetric variants in some
   texts; this module uses the symmetric form and flags it.
"""

from dataclasses import dataclass, field

from .vedic import NAKSHATRAS, RASHIS, nakshatra_of, rashi_of

TOTAL_POINTS = 36

KUTA_MAXIMA = {
    "varna": 1,
    "vashya": 2,
    "tara": 3,
    "yoni": 4,
    "graha_maitri": 5,
    "gana": 6,
    "bhakoot": 7,
    "nadi": 8,
}

assert sum(KUTA_MAXIMA.values()) == TOTAL_POINTS

# Conventional reading thresholds. Widely quoted rather than canonical.
MINIMUM_ACCEPTABLE = 18          # below this a match is classically refused
GOOD_MATCH = 24
EXCELLENT_MATCH = 30

# ---------------------------------------------------------------- varna (1)
# Moon sign maps to varna by element. Water is highest, air lowest.
VARNA_BY_SIGN = {
    "Cancer": "Brahmin", "Scorpio": "Brahmin", "Pisces": "Brahmin",
    "Aries": "Kshatriya", "Leo": "Kshatriya", "Sagittarius": "Kshatriya",
    "Taurus": "Vaishya", "Virgo": "Vaishya", "Capricorn": "Vaishya",
    "Gemini": "Shudra", "Libra": "Shudra", "Aquarius": "Shudra",
}
VARNA_RANK = {"Shudra": 1, "Vaishya": 2, "Kshatriya": 3, "Brahmin": 4}

# --------------------------------------------------------------- vashya (2)
# Groups by Moon sign. Sagittarius and Capricorn split at mid-sign, so this
# needs the degree, not just the sign.
def vashya_group(moon_longitude: float) -> str:
    sign, _sanskrit, degrees = rashi_of(moon_longitude)
    if sign == "Sagittarius":
        return "Manava" if degrees < 15 else "Chatushpada"
    if sign == "Capricorn":
        return "Chatushpada" if degrees < 15 else "Jalachara"
    return {
        "Aries": "Chatushpada", "Taurus": "Chatushpada",
        "Gemini": "Manava", "Virgo": "Manava", "Libra": "Manava",
        "Aquarius": "Manava",
        "Cancer": "Jalachara", "Pisces": "Jalachara",
        "Leo": "Vanachara",
        "Scorpio": "Keeta",
    }[sign]


VASHYA_GROUPS = ("Chatushpada", "Manava", "Jalachara", "Vanachara", "Keeta")

# ------------------------------------------------------------------ yoni (4)
# Each nakshatra has an animal. Indexed to match NAKSHATRAS order.
YONI_ANIMALS = (
    "Horse", "Elephant", "Sheep", "Serpent", "Serpent", "Dog", "Cat",
    "Sheep", "Cat", "Rat", "Rat", "Cow", "Buffalo", "Tiger", "Buffalo",
    "Tiger", "Deer", "Deer", "Dog", "Monkey", "Mongoose", "Monkey",
    "Lion", "Horse", "Lion", "Cow", "Elephant",
)

# The classical enemy pairs. These seven cover all fourteen animals and the
# sources agree on them, unlike the gradations in between.
YONI_ENEMIES = (
    frozenset({"Horse", "Buffalo"}),
    frozenset({"Elephant", "Lion"}),
    frozenset({"Sheep", "Monkey"}),
    frozenset({"Serpent", "Mongoose"}),
    frozenset({"Dog", "Deer"}),
    frozenset({"Cat", "Rat"}),
    frozenset({"Cow", "Tiger"}),
)

YONI_SAME = 4
YONI_ENEMY = 0
# Everything that is neither identical nor a classical enemy. The full 14x14
# friendly/neutral/unfriendly gradation differs so much between texts that
# filling it in would be fabrication, so this is returned instead and the
# kuta is flagged. It is the midpoint, not a hidden guess.
YONI_NEUTRAL = 2

# ---------------------------------------------------------- graha maitri (5)
SIGN_LORDS = {
    "Aries": "Mars", "Taurus": "Venus", "Gemini": "Mercury",
    "Cancer": "Moon", "Leo": "Sun", "Virgo": "Mercury",
    "Libra": "Venus", "Scorpio": "Mars", "Sagittarius": "Jupiter",
    "Capricorn": "Saturn", "Aquarius": "Saturn", "Pisces": "Jupiter",
}

# Classical planetary friendship, read one way at a time: these relations are
# NOT symmetric. Saturn counts Mars an enemy while Mars counts Saturn
# neutral, and that asymmetry is the point of scoring both directions.
PLANET_FRIENDS = {
    "Sun": {"Moon", "Mars", "Jupiter"},
    "Moon": {"Sun", "Mercury"},
    "Mars": {"Sun", "Moon", "Jupiter"},
    "Mercury": {"Sun", "Venus"},
    "Jupiter": {"Sun", "Moon", "Mars"},
    "Venus": {"Mercury", "Saturn"},
    "Saturn": {"Mercury", "Venus"},
}
PLANET_ENEMIES = {
    "Sun": {"Venus", "Saturn"},
    "Moon": set(),
    "Mars": {"Mercury"},
    "Mercury": {"Moon"},
    "Jupiter": {"Mercury", "Venus"},
    "Venus": {"Sun", "Moon"},
    "Saturn": {"Sun", "Moon", "Mars"},
}

# ------------------------------------------------------------------ gana (6)
GANA_BY_NAKSHATRA = {
    "Ashwini": "Deva", "Bharani": "Manushya", "Krittika": "Rakshasa",
    "Rohini": "Manushya", "Mrigashira": "Deva", "Ardra": "Manushya",
    "Punarvasu": "Deva", "Pushya": "Deva", "Ashlesha": "Rakshasa",
    "Magha": "Rakshasa", "Purva Phalguni": "Manushya",
    "Uttara Phalguni": "Manushya", "Hasta": "Deva", "Chitra": "Rakshasa",
    "Swati": "Deva", "Vishakha": "Rakshasa", "Anuradha": "Deva",
    "Jyeshtha": "Rakshasa", "Mula": "Rakshasa",
    "Purva Ashadha": "Manushya", "Uttara Ashadha": "Manushya",
    "Shravana": "Deva", "Dhanishta": "Rakshasa", "Shatabhisha": "Rakshasa",
    "Purva Bhadrapada": "Manushya", "Uttara Bhadrapada": "Manushya",
    "Revati": "Deva",
}

# Symmetric form. Some texts score Deva-Rakshasa and Manushya-Rakshasa
# differently depending on which partner holds which, so gana is flagged.
GANA_POINTS = {
    frozenset({"Deva"}): 6,
    frozenset({"Manushya"}): 6,
    frozenset({"Rakshasa"}): 6,
    frozenset({"Deva", "Manushya"}): 5,
    frozenset({"Deva", "Rakshasa"}): 1,
    frozenset({"Manushya", "Rakshasa"}): 0,
}

# ------------------------------------------------------------------ nadi (8)
NADI_BY_NAKSHATRA = {
    "Ashwini": "Adi", "Ardra": "Adi", "Punarvasu": "Adi",
    "Uttara Phalguni": "Adi", "Hasta": "Adi", "Jyeshtha": "Adi",
    "Mula": "Adi", "Shatabhisha": "Adi", "Purva Bhadrapada": "Adi",
    "Bharani": "Madhya", "Mrigashira": "Madhya", "Pushya": "Madhya",
    "Purva Phalguni": "Madhya", "Chitra": "Madhya", "Anuradha": "Madhya",
    "Purva Ashadha": "Madhya", "Dhanishta": "Madhya",
    "Uttara Bhadrapada": "Madhya",
    "Krittika": "Antya", "Rohini": "Antya", "Ashlesha": "Antya",
    "Magha": "Antya", "Swati": "Antya", "Vishakha": "Antya",
    "Uttara Ashadha": "Antya", "Shravana": "Antya", "Revati": "Antya",
}

# -------------------------------------------------------------------- tara
# Remainder after dividing the inclusive count by 9. The four odd remainders
# are the inauspicious taras: Janma, Vipat, Pratyari and Vadha.
TARA_NAMES = {
    1: "Janma", 2: "Sampat", 3: "Vipat", 4: "Kshema", 5: "Pratyari",
    6: "Sadhaka", 7: "Vadha", 8: "Maitra", 0: "Parama Maitra",
}
INAUSPICIOUS_TARA = (1, 3, 5, 7)

# ------------------------------------------------------------------ bhakoot
# Mutual Moon-sign counts that carry bhakoot dosha.
BHAKOOT_DOSHA_PAIRS = (frozenset({2, 12}), frozenset({4, 10}),
                       frozenset({5, 9}), frozenset({6, 8}))

# Kutas whose published tables genuinely differ between sources.
SOURCE_VARIANCE = {
    "vashya": "the 5x5 group matrix differs between texts; this uses "
              "same=2, Vanachara/Chatushpada=0, Manava/Jalachara=0.5, "
              "else 1",
    "tara": "some texts treat remainder 1 (same star, Janma) as "
            "auspicious rather than inauspicious",
    "yoni": "only the poles are implemented. Same animal scores 4 and a "
            "classical enemy pair scores 0; everything between returns "
            "the neutral 2 because the 14x14 gradation is not agreed",
    "gana": "symmetric form used; some texts score the Rakshasa pairings "
            "asymmetrically by which partner holds which gana",
    "bhakoot": "the 2/12 pairing is treated as a dosha here; some texts "
               "score it fully",
}


@dataclass
class KutaResult:
    name: str
    points: float
    maximum: int
    a_value: str
    b_value: str
    note: str = ""

    @property
    def fraction(self) -> float:
        return self.points / self.maximum


@dataclass
class AshtakootaResult:
    total: float
    maximum: int
    kutas: dict = field(default_factory=dict)
    verdict: str = ""
    source_variance: dict = field(default_factory=dict)
    caveats: list = field(default_factory=list)


def _inclusive_count(from_index: int, to_index: int, modulus: int) -> int:
    """Classical counting: the starting position counts as 1."""
    return ((to_index - from_index) % modulus) + 1


def varna_kuta(moon_a: float, moon_b: float) -> KutaResult:
    """Asymmetric by design: scores only when B's varna is not lower than A's.

    In the tradition A is the bride and B the groom, and the point is awarded
    when the groom's varna equals or exceeds the bride's. Reversing the two
    arguments therefore changes the result, which is a property of the system
    rather than a bug here.
    """
    sign_a = rashi_of(moon_a)[0]
    sign_b = rashi_of(moon_b)[0]
    va, vb = VARNA_BY_SIGN[sign_a], VARNA_BY_SIGN[sign_b]
    points = 1 if VARNA_RANK[vb] >= VARNA_RANK[va] else 0
    return KutaResult("varna", points, 1, va, vb,
                      "asymmetric: awarded when B's varna is not lower")


def vashya_kuta(moon_a: float, moon_b: float) -> KutaResult:
    ga, gb = vashya_group(moon_a), vashya_group(moon_b)
    if ga == gb:
        points = 2.0
    elif {ga, gb} == {"Vanachara", "Chatushpada"}:
        points = 0.0
    elif {ga, gb} == {"Manava", "Jalachara"}:
        points = 0.5
    else:
        points = 1.0
    return KutaResult("vashya", points, 2, ga, gb)


def tara_kuta(moon_a: float, moon_b: float) -> KutaResult:
    nak_a, nak_b = nakshatra_of(moon_a), nakshatra_of(moon_b)
    forward = _inclusive_count(nak_a.index, nak_b.index, 27) % 9
    backward = _inclusive_count(nak_b.index, nak_a.index, 27) % 9
    points = 0.0
    for remainder in (forward, backward):
        if remainder not in INAUSPICIOUS_TARA:
            points += 1.5
    note = (f"A to B: {TARA_NAMES[forward]}; "
            f"B to A: {TARA_NAMES[backward]}")
    return KutaResult("tara", points, 3, nak_a.name, nak_b.name, note)


def yoni_kuta(moon_a: float, moon_b: float) -> KutaResult:
    nak_a, nak_b = nakshatra_of(moon_a), nakshatra_of(moon_b)
    animal_a = YONI_ANIMALS[nak_a.index]
    animal_b = YONI_ANIMALS[nak_b.index]
    if animal_a == animal_b:
        points, note = YONI_SAME, "same yoni"
    elif frozenset({animal_a, animal_b}) in YONI_ENEMIES:
        points, note = YONI_ENEMY, "classical enemy pair"
    else:
        points, note = YONI_NEUTRAL, ("neither identical nor an enemy pair; "
                                      "neutral value, see SOURCE_VARIANCE")
    return KutaResult("yoni", points, 4, animal_a, animal_b, note)


def _friendship(of_planet: str, toward: str) -> str:
    if of_planet == toward:
        return "self"
    if toward in PLANET_FRIENDS[of_planet]:
        return "friend"
    if toward in PLANET_ENEMIES[of_planet]:
        return "enemy"
    return "neutral"


def graha_maitri_kuta(moon_a: float, moon_b: float) -> KutaResult:
    lord_a = SIGN_LORDS[rashi_of(moon_a)[0]]
    lord_b = SIGN_LORDS[rashi_of(moon_b)[0]]
    if lord_a == lord_b:
        return KutaResult("graha_maitri", 5, 5, lord_a, lord_b, "same lord")
    a_to_b = _friendship(lord_a, lord_b)
    b_to_a = _friendship(lord_b, lord_a)
    pair = {a_to_b, b_to_a}
    if pair == {"friend"}:
        points = 5.0
    elif pair == {"friend", "neutral"}:
        points = 4.0
    elif pair == {"neutral"}:
        points = 3.0
    elif pair == {"friend", "enemy"}:
        points = 1.0
    elif pair == {"neutral", "enemy"}:
        points = 0.5
    else:
        points = 0.0
    return KutaResult("graha_maitri", points, 5, lord_a, lord_b,
                      f"{lord_a}->{lord_b}: {a_to_b}; "
                      f"{lord_b}->{lord_a}: {b_to_a}")


def gana_kuta(moon_a: float, moon_b: float) -> KutaResult:
    ga = GANA_BY_NAKSHATRA[nakshatra_of(moon_a).name]
    gb = GANA_BY_NAKSHATRA[nakshatra_of(moon_b).name]
    points = GANA_POINTS[frozenset({ga, gb})]
    return KutaResult("gana", points, 6, ga, gb)


def bhakoot_kuta(moon_a: float, moon_b: float) -> KutaResult:
    sign_a = int(moon_a % 360 // 30)
    sign_b = int(moon_b % 360 // 30)
    forward = _inclusive_count(sign_a, sign_b, 12)
    backward = _inclusive_count(sign_b, sign_a, 12)
    dosha = frozenset({forward, backward}) in BHAKOOT_DOSHA_PAIRS
    points = 0 if dosha else 7
    note = (f"mutual count {forward}/{backward}"
            + (" — bhakoot dosha" if dosha else ""))
    return KutaResult("bhakoot", points, 7, RASHIS[sign_a], RASHIS[sign_b],
                      note)


def nadi_kuta(moon_a: float, moon_b: float) -> KutaResult:
    na = NADI_BY_NAKSHATRA[nakshatra_of(moon_a).name]
    nb = NADI_BY_NAKSHATRA[nakshatra_of(moon_b).name]
    points = 0 if na == nb else 8
    note = "same nadi — nadi dosha" if na == nb else "different nadi"
    return KutaResult("nadi", points, 8, na, nb, note)


KUTA_FUNCTIONS = (varna_kuta, vashya_kuta, tara_kuta, yoni_kuta,
                  graha_maitri_kuta, gana_kuta, bhakoot_kuta, nadi_kuta)


def verdict_for(total: float) -> str:
    if total >= EXCELLENT_MATCH:
        return "excellent by the classical thresholds"
    if total >= GOOD_MATCH:
        return "good by the classical thresholds"
    if total >= MINIMUM_ACCEPTABLE:
        return "acceptable by the classical thresholds"
    return "below the conventional minimum of 18"


def ashtakoota(moon_a: float, moon_b: float) -> AshtakootaResult:
    """Score two SIDEREAL Moon longitudes out of 36.

    Argument order matters: varna and tara are directionally asymmetric, and
    in the tradition A is the bride and B the groom.
    """
    results = {}
    total = 0.0
    for fn in KUTA_FUNCTIONS:
        r = fn(moon_a, moon_b)
        results[r.name] = r
        total += r.points

    caveats = [
        "Computed from the two Moon positions alone. Nothing else in either "
        "chart is considered.",
        "Cancellation rules (dosha parihara) are not implemented, so a "
        "bhakoot or nadi dosha here may be classically cancellable. Treat "
        "the total as a floor, not a final reading.",
        "Ashtakoota is a screening tool from the arranged-marriage "
        "tradition. A low total is a statement about these eight factors, "
        "not a verdict on a relationship.",
    ]
    if results["nadi"].points == 0:
        caveats.append(
            "Nadi dosha present, and nadi carries the largest single weight "
            "at 8 points, so it dominates a low total.")
    if results["bhakoot"].points == 0:
        caveats.append(
            "Bhakoot dosha present. Classically this is the dosha most often "
            "cancelled, commonly when graha maitri is strong.")

    return AshtakootaResult(
        total=round(total, 2),
        maximum=TOTAL_POINTS,
        kutas=results,
        verdict=verdict_for(total),
        source_variance={k: v for k, v in SOURCE_VARIANCE.items()
                         if results[k].points < results[k].maximum},
        caveats=caveats,
    )
