"""
vedic — sidereal positions, nakshatras, and the Vimshottari dasha timeline.

Three things, in increasing order of value:

  1. Sidereal longitudes (Lahiri ayanamsa by default). The same sky as the
     tropical chart with the ayanamsa subtracted. Cheap, and available from
     anywhere.
  2. The 27 nakshatras with padas. The Moon's nakshatra at birth is the
     janma nakshatra and it seeds the dasha, which makes it the single most
     birth-time-sensitive value in the chart.
  3. The Vimshottari dasha. A 120-year clock set at birth and never
     recalculated. This is the part nothing else in this engine does:
     pinnacles give decade arcs and transits give weeks, and nothing sits
     between them with this resolution over a whole life.

A dasha is NOT a transit. It does not ask where the planets are now. The
sequence, the order and the period lengths are identical for everyone; the
only personal input is the Moon's position at birth, which decides where in
the fixed cycle you start and how much of that first period is already spent.

Caveat worth keeping in view: the dasha is arithmetic and knows nothing about
a life. It describes a climate, not events, and read as prediction it will be
wrong in specifics.
"""

from dataclasses import dataclass
from datetime import date, timedelta

from .ephemeris_core import sidereal_positions, sidereal_ascmc

# A nakshatra spans 13 deg 20 min; a pada is a quarter of that.
NAKSHATRA_ARC = 360 / 27
PADA_ARC = NAKSHATRA_ARC / 4

# Tropical year in days, matching the conventional dasha reckoning.
DASHA_YEAR_DAYS = 365.2425

NAKSHATRAS = (
    "Ashwini", "Bharani", "Krittika", "Rohini", "Mrigashira", "Ardra",
    "Punarvasu", "Pushya", "Ashlesha", "Magha", "Purva Phalguni",
    "Uttara Phalguni", "Hasta", "Chitra", "Swati", "Vishakha", "Anuradha",
    "Jyeshtha", "Mula", "Purva Ashadha", "Uttara Ashadha", "Shravana",
    "Dhanishta", "Shatabhisha", "Purva Bhadrapada", "Uttara Bhadrapada",
    "Revati",
)

RASHIS = (
    "Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo",
    "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces",
)

RASHI_SANSKRIT = (
    "Mesha", "Vrishabha", "Mithuna", "Karka", "Simha", "Kanya",
    "Tula", "Vrischika", "Dhanu", "Makara", "Kumbha", "Meena",
)

# The nine dasha lords in their fixed order, with period lengths in years.
# These always total 120 and the order never varies between charts.
DASHA_LORDS = (
    ("Ketu", 7), ("Venus", 20), ("Sun", 6), ("Moon", 10), ("Mars", 7),
    ("Rahu", 18), ("Jupiter", 16), ("Saturn", 19), ("Mercury", 17),
)

DASHA_TOTAL_YEARS = 120

assert sum(span for _, span in DASHA_LORDS) == DASHA_TOTAL_YEARS
assert len(NAKSHATRAS) == 27
assert len(DASHA_LORDS) == 9

# Nakshatra lords cycle through the nine in order, three times over 27.
NAKSHATRA_LORDS = tuple(DASHA_LORDS[i % 9][0] for i in range(27))

# Grahas used in a Vedic chart. No Uranus, Neptune or Pluto: the seven
# visible bodies plus the two lunar nodes, which is the classical set.
GRAHAS = ("sun", "moon", "mercury", "venus", "mars", "jupiter", "saturn")


@dataclass(frozen=True)
class NakshatraPosition:
    name: str
    index: int          # 0-26
    pada: int           # 1-4
    lord: str
    degrees_into: float  # how far through the nakshatra, in degrees

    @property
    def fraction_elapsed(self) -> float:
        return self.degrees_into / NAKSHATRA_ARC


@dataclass(frozen=True)
class DashaPeriod:
    lord: str
    start: date
    end: date
    level: int           # 1 maha, 2 antar, 3 pratyantar
    partial: bool = False   # true only for the period in progress at birth

    def contains(self, when: date) -> bool:
        return self.start <= when < self.end


def nakshatra_of(sidereal_longitude: float) -> NakshatraPosition:
    """Which nakshatra and pada a sidereal longitude falls in."""
    lon = sidereal_longitude % 360
    index = int(lon // NAKSHATRA_ARC)
    into = lon % NAKSHATRA_ARC
    return NakshatraPosition(
        name=NAKSHATRAS[index],
        index=index,
        pada=int(into // PADA_ARC) + 1,
        lord=NAKSHATRA_LORDS[index],
        degrees_into=into,
    )


def rashi_of(sidereal_longitude: float) -> tuple[str, str, float]:
    """(english_sign, sanskrit_sign, degrees_into_sign)."""
    lon = sidereal_longitude % 360
    i = int(lon // 30)
    return RASHIS[i], RASHI_SANSKRIT[i], lon % 30


def whole_sign_house_from(sidereal_longitude: float,
                          lagna_longitude: float) -> int:
    """Vedic charts use whole-sign houses counted from the lagna's sign."""
    return (int(sidereal_longitude // 30) - int(lagna_longitude // 30)) % 12 + 1


def _offset(anchor: date, days: float) -> date:
    """anchor shifted by a fractional number of days, rounded to the nearest.

    date arithmetic is whole-day only, so the rounding has to happen here and
    be measured from a fixed anchor; doing it incrementally compounds.
    """
    return anchor + timedelta(days=round(days))


def _lord_index(lord: str) -> int:
    for i, (name, _span) in enumerate(DASHA_LORDS):
        if name == lord:
            return i
    raise ValueError(f"unknown dasha lord {lord!r}")


def mahadasha_sequence(moon_longitude: float, birth: date,
                       span_years: int = DASHA_TOTAL_YEARS
                       ) -> list[DashaPeriod]:
    """The mahadasha sequence from birth.

    The first period is the one already in progress when the native is born,
    so only its remaining balance applies. Getting that balance wrong shifts
    every later boundary, which is why it is computed from the Moon's exact
    position inside its nakshatra rather than from the nakshatra alone.
    """
    nak = nakshatra_of(moon_longitude)
    start_index = _lord_index(nak.lord)
    first_span = DASHA_LORDS[start_index][1]
    balance_years = first_span * (1 - nak.fraction_elapsed)

    # Boundaries are measured as a running total from the birth date rather
    # than by chaining date additions. date + timedelta truncates to whole
    # days, so chaining would discard each period's fractional day and the
    # error would compound across the sequence.
    periods = []
    elapsed_years = 0.0
    lord_index = start_index
    span = balance_years
    first = True

    while elapsed_years < span_years:
        start = _offset(birth, elapsed_years * DASHA_YEAR_DAYS)
        elapsed_years += span
        end = _offset(birth, elapsed_years * DASHA_YEAR_DAYS)
        periods.append(DashaPeriod(DASHA_LORDS[lord_index][0], start, end,
                                   level=1, partial=first))
        first = False
        lord_index = (lord_index + 1) % 9
        span = DASHA_LORDS[lord_index][1]
    return periods


def subdivide(period: DashaPeriod) -> list[DashaPeriod]:
    """Split a period into its nine sub-periods.

    Sub-periods run in the same fixed lord order, starting from the parent's
    own lord, each taking its own share of the parent's duration
    (lord_span / 120). Applied to a mahadasha this gives antardashas; applied
    again it gives pratyantardashas.
    """
    total_days = (period.end - period.start).days
    start_index = _lord_index(period.lord)
    # Same reason as mahadasha_sequence: accumulate a fraction of the parent
    # and measure every boundary from the parent's start, so the nine
    # sub-periods cover the parent exactly instead of losing a day each to
    # truncation.
    out = []
    elapsed_years = 0.0
    for n in range(9):
        lord, span = DASHA_LORDS[(start_index + n) % 9]
        start = _offset(period.start,
                        total_days * elapsed_years / DASHA_TOTAL_YEARS)
        elapsed_years += span
        end = _offset(period.start,
                      total_days * elapsed_years / DASHA_TOTAL_YEARS)
        out.append(DashaPeriod(lord, start, end, level=period.level + 1))
    return out


def dasha_at(moon_longitude: float, birth: date, when: date) -> dict:
    """The three nested dasha levels active on a given date."""
    maha = next((p for p in mahadasha_sequence(moon_longitude, birth)
                 if p.contains(when)), None)
    if maha is None:
        return {"maha": None, "antar": None, "pratyantar": None}
    antar = next((p for p in subdivide(maha) if p.contains(when)), None)
    pratyantar = (next((p for p in subdivide(antar) if p.contains(when)), None)
                  if antar else None)
    return {
        "maha": maha,
        "antar": antar,
        "pratyantar": pratyantar,
        "label": " / ".join(p.lord for p in (maha, antar, pratyantar) if p),
    }


def vedic_chart(year: int, month: int, day: int, hour_ut: float,
                lat: float, lon: float, birth_date: date | None = None,
                on_date: date | None = None) -> dict:
    """Full sidereal chart with nakshatras, houses and the dasha position.

    birth_date is the LOCAL calendar date, which can differ from the UT date
    used for the position calculation. The dasha clock runs from the local
    birth date.
    """
    positions = sidereal_positions(year, month, day, hour_ut)
    asc, mc = sidereal_ascmc(year, month, day, hour_ut, lat, lon)

    rahu = positions["true_node"].longitude
    graha = {name: positions[name].longitude for name in GRAHAS}
    graha["rahu"] = rahu
    graha["ketu"] = (rahu + 180) % 360

    planets = {}
    for name, longitude in graha.items():
        english, sanskrit, into = rashi_of(longitude)
        planets[name] = {
            "longitude": round(longitude, 4),
            "rashi": english,
            "rashi_sanskrit": sanskrit,
            "degrees": round(into, 4),
            "house": whole_sign_house_from(longitude, asc),
            "nakshatra": nakshatra_of(longitude).name,
            "pada": nakshatra_of(longitude).pada,
            "retrograde": (positions[name].retrograde
                           if name in positions else True),
        }

    lagna_rashi, lagna_sanskrit, lagna_deg = rashi_of(asc)
    moon_nak = nakshatra_of(graha["moon"])

    out = {
        "ayanamsa": round(positions["_ayanamsa"], 6),
        "lagna": {
            "longitude": round(asc, 4),
            "rashi": lagna_rashi,
            "rashi_sanskrit": lagna_sanskrit,
            "degrees": round(lagna_deg, 4),
            "nakshatra": nakshatra_of(asc).name,
            "pada": nakshatra_of(asc).pada,
        },
        "mc": round(mc, 4),
        "planets": planets,
        "janma_nakshatra": {
            "name": moon_nak.name,
            "pada": moon_nak.pada,
            "lord": moon_nak.lord,
        },
        "moon_rashi": rashi_of(graha["moon"])[0],
    }

    if birth_date is not None:
        when = on_date or date.today()
        active = dasha_at(graha["moon"], birth_date, when)
        out["dasha"] = {
            "as_of": when.isoformat(),
            "label": active.get("label"),
            "maha": _period_dict(active["maha"]),
            "antar": _period_dict(active["antar"]),
            "pratyantar": _period_dict(active["pratyantar"]),
        }
    return out


def _period_dict(period: DashaPeriod | None) -> dict | None:
    if period is None:
        return None
    return {
        "lord": period.lord,
        "start": period.start.isoformat(),
        "end": period.end.isoformat(),
        "partial": period.partial,
    }
