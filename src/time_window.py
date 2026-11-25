"""
time window layer: what a chart can and cannot say when the birth time is
unknown. Consumes ephemeris_core, astrology, human_design and degree_theory,
never imports swisseph.

With no birth time, the honest chart is not the noon chart. It is every
chart the person could have been born with, across the whole local birth
day. Most of it does not move: Saturn does not change sign between midnight
and midnight. Some of it moves a lot: the Ascendant passes through every
sign, the Moon travels about thirteen degrees, and a Human Design type can
flip when the Moon completes a channel.

So this layer sweeps the birth day and reports each field as a list of
segments, each segment a value and the span of time it holds for:

    [{"value": "Generator",              "start_jd": ..., "end_jd": ...},
     {"value": "Manifesting Generator",  "start_jd": ..., "end_jd": ...}]

One segment means the field is stable, and can be stated. More than one
means it depends on the birth time, and must be shown as a range. Boundaries
are found by bisection, so they are exact to the stated precision rather
than to the sampling step.

The sampling step is a trade. A value that changed and changed back inside
one step would be missed. At ten minutes that needs a body to cross a
boundary twice in ten minutes, which the Ascendant near the poles is the
only realistic candidate for, and the Ascendant is reported as uncertain
all day regardless.

Times here are Julian days in UT. Converting a segment to local clock time
needs the birthplace timezone, which is the API layer's job.
"""

from functools import lru_cache
from math import ceil

from .ephemeris_core import calc_chart_at_jd, jd_to_datetime_tuple
from .astrology import SIGNS, get_aspects, whole_sign_house
from .degree_theory import degree_sign
from .human_design import compute_hd_chart

MINUTE = 1 / 1440

STEP_MINUTES = 10
PRECISION_MINUTES = 0.5


def _sign(lon: float) -> str:
    return SIGNS[int(lon % 360 // 30)]


def segments(value_at, jd_start: float, jd_end: float,
             step_minutes: float = STEP_MINUTES,
             precision_minutes: float = PRECISION_MINUTES) -> list[dict]:
    """
    Split [jd_start, jd_end] into runs where value_at(jd) is constant.
    value_at must return something comparable with ==.
    """
    step = step_minutes * MINUTE
    n = max(1, ceil((jd_end - jd_start) / step))
    grid = [jd_start + i * step for i in range(n)] + [jd_end]
    values = [value_at(jd) for jd in grid]

    out = []
    seg_start = jd_start
    current = values[0]
    for i in range(1, len(grid)):
        lo = grid[i - 1]
        # A step can hide more than one change; keep splitting until the
        # value at the end of the step is the one we are carrying.
        while current != values[i]:
            hi = grid[i]
            while hi - lo > precision_minutes * MINUTE:
                mid = (lo + hi) / 2
                if value_at(mid) == current:
                    lo = mid
                else:
                    hi = mid
            out.append({"value": current, "start_jd": seg_start, "end_jd": hi})
            seg_start = hi
            current = value_at(hi)
            lo = hi
    out.append({"value": current, "start_jd": seg_start, "end_jd": jd_end})
    return out


def summarise(segs: list[dict]) -> dict:
    """Segments plus the two facts a caller usually wants first."""
    seen = []
    for s in segs:
        if s["value"] not in seen:
            seen.append(s["value"])
    return {"stable": len(segs) == 1, "values": seen, "segments": segs}


def _longitude_arc(lon_at, jd_start: float, jd_end: float, samples: int = 49) -> dict:
    """
    The stretch of zodiac a body covers across the window, following its
    actual motion so a Moon crossing 0 Aries reads as 355 to 8, not 8 to 355.
    Stations inside one day are negligible for this purpose.
    """
    jds = [jd_start + (jd_end - jd_start) * i / (samples - 1) for i in range(samples)]
    lons = [lon_at(jd) for jd in jds]
    unwrapped = [lons[0]]
    for a, b in zip(lons, lons[1:]):
        d = (b - a + 180) % 360 - 180
        unwrapped.append(unwrapped[-1] + d)
    low, high = min(unwrapped), max(unwrapped)
    return {
        "from_longitude": round(low % 360, 4),
        "to_longitude": round(high % 360, 4),
        "arc_degrees": round(high - low, 4),
    }


def astrology_window(jd_start: float, jd_end: float, lat: float, lon: float) -> dict:
    """Every astrology field that can change across the window, segmented."""

    @lru_cache(maxsize=None)
    def chart(jd):
        return calc_chart_at_jd(jd, lat, lon)

    first = chart(jd_start)
    out = {
        "ascendant_sign": summarise(segments(lambda j: _sign(chart(j).ascendant), jd_start, jd_end)),
        "mc_sign": summarise(segments(lambda j: _sign(chart(j).mc), jd_start, jd_end)),
        "ascendant_arc": _longitude_arc(lambda j: chart(j).ascendant, jd_start, jd_end),
        "planets": {},
        "aspects": {"stable": [], "time_dependent": []},
    }

    for name in first.planets:
        lon_at = lambda j, n=name: chart(j).planets[n].longitude
        out["planets"][name] = {
            "sign": summarise(segments(lambda j, f=lon_at: _sign(f(j)), jd_start, jd_end)),
            "degree_sign": summarise(segments(lambda j, f=lon_at: degree_sign(f(j)), jd_start, jd_end)),
            "house_whole_sign": summarise(segments(
                lambda j, n=name: whole_sign_house(chart(j).planets[n].longitude, chart(j).ascendant),
                jd_start, jd_end)),
            "retrograde": summarise(segments(
                lambda j, n=name: chart(j).planets[n].retrograde, jd_start, jd_end)),
            "arc": _longitude_arc(lon_at, jd_start, jd_end),
        }

    # Aspects: any pair that holds an aspect at some sampled moment is a
    # candidate, then each candidate is segmented on its own.
    def aspect_keys(jd):
        return {(a["planet_a"], a["planet_b"]): a["aspect"] for a in get_aspects(chart(jd))}

    step = STEP_MINUTES * MINUTE
    n = max(1, ceil((jd_end - jd_start) / step))
    candidates = set()
    for i in range(n + 1):
        candidates.update(aspect_keys(min(jd_start + i * step, jd_end)).keys())

    for pair in sorted(candidates):
        segs = segments(lambda j, p=pair: aspect_keys(j).get(p), jd_start, jd_end)
        entry = {"planet_a": pair[0], "planet_b": pair[1]}
        if len(segs) == 1:
            out["aspects"]["stable"].append({**entry, "aspect": segs[0]["value"]})
        else:
            out["aspects"]["time_dependent"].append({**entry, **summarise(segs)})

    return out


HD_FIELDS = ("type_", "authority", "profile", "definition", "incarnation_cross",
             "variable", "strategy", "not_self_theme")


def human_design_window(jd_start: float, jd_end: float, lat: float, lon: float) -> dict:
    """Every Human Design field that can change across the window, segmented."""

    @lru_cache(maxsize=None)
    def hd(jd):
        y, m, d, h = jd_to_datetime_tuple(jd)
        return compute_hd_chart(y, m, d, h, lat, lon)

    first = hd(jd_start)
    out = {}
    for field in HD_FIELDS:
        key = "type" if field == "type_" else field
        out[key] = summarise(segments(lambda j, f=field: getattr(hd(j), f), jd_start, jd_end))

    out["defined_centers"] = summarise(segments(
        lambda j: tuple(sorted(hd(j).defined_centers)), jd_start, jd_end))
    out["defined_channels"] = summarise(segments(
        lambda j: tuple(sorted(tuple(c) for c in hd(j).defined_channels)), jd_start, jd_end))

    for side in ("personality", "design"):
        out[side] = {}
        for body in getattr(first, side):
            out[side][body] = summarise(segments(
                lambda j, s=side, b=body: (getattr(hd(j), s)[b].gate, getattr(hd(j), s)[b].line),
                jd_start, jd_end))

    return out


# ---------------------------------------------------------------------------
# Date-driven views. Each asks the same question as above, holding the
# target date fixed and letting only the birth moment move.
# ---------------------------------------------------------------------------

def progressed_window(jd_start: float, jd_end: float, target_jd: float,
                      lat: float, lon: float) -> dict:
    """
    Progressed positions for a fixed target date, across every possible
    birth moment. A day of birth uncertainty is a day of progressed motion,
    so the progressed Moon is as uncertain as the natal one.
    """
    from .derived_charts import TROPICAL_YEAR
    from .ephemeris_core import calc_at_jd

    @lru_cache(maxsize=None)
    def prog(birth_jd):
        return calc_at_jd(birth_jd + (target_jd - birth_jd) / TROPICAL_YEAR)

    @lru_cache(maxsize=None)
    def natal_asc(birth_jd):
        return calc_chart_at_jd(birth_jd, lat, lon).ascendant

    out = {"planets": {}}
    for name in prog(jd_start):
        lon_at = lambda j, n=name: prog(j)[n]["longitude"]
        out["planets"][name] = {
            "sign": summarise(segments(lambda j, f=lon_at: _sign(f(j)), jd_start, jd_end)),
            "natal_house_whole_sign": summarise(segments(
                lambda j, f=lon_at: whole_sign_house(f(j), natal_asc(j)), jd_start, jd_end)),
            "arc": _longitude_arc(lon_at, jd_start, jd_end),
        }
    return out


def profection_window(jd_start: float, jd_end: float, lat: float, lon: float,
                      profected_house: int) -> dict:
    """
    The profected house is pure age arithmetic and never uncertain. The sign
    on it, and so the Lord of the Year, hangs entirely on the Ascendant.
    """
    from .derived_charts import TRADITIONAL_RULERS

    @lru_cache(maxsize=None)
    def sign_idx(jd):
        return int(calc_chart_at_jd(jd, lat, lon).ascendant % 360 // 30)

    sign_at = lambda j: SIGNS[(sign_idx(j) + profected_house - 1) % 12]
    return {
        "profected_sign": summarise(segments(sign_at, jd_start, jd_end)),
        "lord_of_year": summarise(segments(lambda j: TRADITIONAL_RULERS[sign_at(j)], jd_start, jd_end)),
    }


def transit_window(jd_start: float, jd_end: float, lat: float, lon: float,
                   transiting: dict) -> dict:
    """
    Transit aspects to a natal chart whose birth moment is unknown. The sky
    on the target date is fixed; the natal points move under it.
    """
    from .derived_charts import synastry_aspects

    @lru_cache(maxsize=None)
    def natal(jd):
        return calc_chart_at_jd(jd, lat, lon)

    def natal_positions(jd):
        return {n: {"longitude": p.longitude} for n, p in natal(jd).planets.items()}

    t_positions = {"t_" + k: v for k, v in transiting.items()}

    def aspect_keys(jd):
        return {(a["a"], a["b"]): a["aspect"]
                for a in synastry_aspects(t_positions, natal_positions(jd))}

    step = STEP_MINUTES * MINUTE
    n = max(1, ceil((jd_end - jd_start) / step))
    candidates = set()
    for i in range(n + 1):
        candidates.update(aspect_keys(min(jd_start + i * step, jd_end)).keys())

    out = {"aspects": {"stable": [], "time_dependent": []}, "natal_house_whole_sign": {}}
    for pair in sorted(candidates):
        segs = segments(lambda j, p=pair: aspect_keys(j).get(p), jd_start, jd_end)
        entry = {"a": pair[0], "b": pair[1]}
        if len(segs) == 1:
            out["aspects"]["stable"].append({**entry, "aspect": segs[0]["value"]})
        else:
            out["aspects"]["time_dependent"].append({**entry, **summarise(segs)})

    for name, p in transiting.items():
        out["natal_house_whole_sign"][name] = summarise(segments(
            lambda j, L=p["longitude"]: whole_sign_house(L, natal(j).ascendant), jd_start, jd_end))
    return out


# ---------------------------------------------------------------------------
# Comparing two charts when a birth time is unknown
# ---------------------------------------------------------------------------

#: The four angles complete a full circuit of the zodiac in one day, so over
#: a whole birth day they cover every degree. That is asserted rather than
#: sampled: sampling the Ascendant near the poles can step more than 180
#: degrees between samples, which would unwrap wrongly and understate the
#: arc. The honest value is "all of it".
FULL_TURN = (0.0, 360.0)

ANGLE_POINTS = ("asc", "mc", "dsc", "ic")


def point_ranges(jd_start: float, jd_end: float, lat: float, lon: float,
                 samples: int = 49) -> dict:
    """
    The unwrapped longitude interval each comparison point covers across the
    window, for a chart whose birth time is unknown.

    Planets are sampled and unwrapped, which is safe because the fastest of
    them, the Moon, moves about 15 degrees a day and so a fraction of a
    degree between samples. The angles are not sampled; see FULL_TURN.
    """
    from .synastry import chart_points

    jds = [jd_start + (jd_end - jd_start) * i / (samples - 1) for i in range(samples)]
    charts = [calc_chart_at_jd(j, lat, lon) for j in jds]
    series: dict[str, list[float]] = {}
    for chart in charts:
        for name, value in chart_points(chart).items():
            series.setdefault(name, []).append(value)

    out = {}
    for name, lons in series.items():
        if name in ANGLE_POINTS:
            out[name] = FULL_TURN
            continue
        unwrapped = [lons[0]]
        for a, b in zip(lons, lons[1:]):
            unwrapped.append(unwrapped[-1] + ((b - a + 180) % 360 - 180))
        out[name] = (min(unwrapped), max(unwrapped))
    return out


def fixed_point_ranges(chart) -> dict:
    """Zero-width intervals for a chart whose birth time is known."""
    from .synastry import chart_points
    return {name: (lon, lon) for name, lon in chart_points(chart).items()}


def stable_signs(ranges: dict) -> dict:
    """
    Sign for each point, kept only where the point stayed in one sign across
    the whole interval. Points that crossed a cusp are left out: a body that
    could be in Pisces or Aries has no sign to report.
    """
    out = {}
    for name, (lo, hi) in ranges.items():
        if hi - lo >= 30:
            continue
        if _sign(lo) != _sign(hi):
            continue
        out[name] = {
            "sign": _sign(lo),
            "from_longitude": round(lo % 360, 4),
            "to_longitude": round(hi % 360, 4),
            "exact": lo == hi,
        }
    return out


def midpoint_ranges(ranges_a: dict, ranges_b: dict) -> dict:
    """
    Composite midpoint interval for each shared point.

    The midpoint of two intervals is the interval of the midpoints, so its
    width is the mean of the two widths: half a day of Moon motion rather
    than a whole one. It is still an interval, and stable_signs decides
    whether it has a sign worth stating.
    """
    from .derived_charts import circular_midpoint
    out = {}
    for name, (a_lo, a_hi) in ranges_a.items():
        if name not in ranges_b or name in ANGLE_POINTS:
            continue
        b_lo, b_hi = ranges_b[name]
        lo = circular_midpoint(a_lo % 360, b_lo % 360)
        # Keep the second endpoint on the same branch as the first, so an
        # interval straddling 0 Aries stays unwrapped.
        hi_raw = circular_midpoint(a_hi % 360, b_hi % 360)
        hi = lo + ((hi_raw - lo) % 360)
        out[name] = (lo, hi) if hi >= lo else (hi, lo)
    return out
