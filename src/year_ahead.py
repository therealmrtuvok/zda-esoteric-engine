"""
The twelve months ahead, assembled from the cycles that are already running.

Nothing here is a new technique. It composes five existing layers and, more
importantly, resolves them onto one timeline with real dates, because the
useful question is not "what is my personal year" but "what changes, and
when, and what should I do in which window".

The layers and the frame each one belongs to:

  personal year / month    date arithmetic only, no chart, never uncertain
  pinnacles                date arithmetic only, same
  Lord of the Year         profections, a TROPICAL technique
  dasha                    Vimshottari, SIDEREAL, seeded by the Moon
  slow transits            SIDEREAL here, to match the dasha it sits beside

Mixing zodiacs inside one payload is deliberate, not an oversight: each
technique is read in the zodiac it was built in, and every section names its
own `zodiac` so a caller can never mistake which frame a number came from.

WHAT AN UNKNOWN BIRTH TIME COSTS

Each layer degrades differently, and the difference is the whole reason this
module exists rather than a caller stitching the pieces together:

  personal year, month, pinnacles   unaffected, they need only the date
  profected HOUSE                   unaffected, it is age arithmetic
  profected SIGN, Lord of the Year  withheld: the Ascendant covers all 360
                                    degrees in a day, so every sign and
                                    several lords are possible
  dasha                             withheld UNLESS every hour of the birth
                                    day agrees. The Moon moves about 13
                                    degrees a day and a nakshatra is 13
                                    degrees 20 minutes wide, so an unknown
                                    time can change the seeding nakshatra
                                    outright, and even inside one nakshatra
                                    the balance at birth moves every boundary
                                    date by up to the length of a whole
                                    mahadasha. This is checked, not assumed.
  transiting SIGN changes           unaffected, the sky on a date is fixed
  transiting HOUSE changes          withheld, they are counted from the lagna

So an unknown time does not return a thinner version of the same answer. It
returns the parts that are actually known, and says which parts it dropped
and why. A noon chart would return all of it and all of it would look equally
solid, which is the failure this avoids.
"""
from datetime import date, timedelta
from functools import lru_cache

from .numerology import (birthday_number, life_path, personal_month,
                         personal_year)
from .pinnacles import (challenge_numbers, current_pinnacle, pinnacle_ages,
                        pinnacle_numbers)
from .derived_charts import TRADITIONAL_RULERS, completed_age
from .ephemeris_core import calc_chart
from .house_rulers import dignity, sign_of, whole_sign_house_of
from .vedic import (dasha_at, rashi_of, sidereal_ascmc, sidereal_positions,
                    whole_sign_house_from)

# Bodies slow enough that an ingress is a theme rather than a passing mood.
# The Moon changes sign every two days and belongs in a daily reading, not a
# yearly one; the outers are sidereal-irrelevant and rule nothing.
SLOW_BODIES = ("jupiter", "saturn", "true_node")

NODE_LABEL = {"true_node": "rahu"}

# Sampled in LOCAL clock time, not UT. The birth day that is unknown is the
# local one, and for a zone far from UTC the UT day is a different 24 hours.
LOCAL_SAMPLE_HOURS = (0.0, 3.0, 6.0, 9.0, 12.0, 15.0, 18.0, 21.0, 23.99)


# ── small helpers ──────────────────────────────────────────────────────

def _next_month(d: date) -> date:
    """The FIRST of the following month. Used to walk month starts, never to
    advance a dated span: it discards the day of the month."""
    return (d.replace(day=28) + timedelta(days=5)).replace(day=1)


def _add_months(d: date, n: int) -> date:
    """
    The same day of the month, n months on, clamped to the last day of the
    target month where it does not exist. 31 Jan plus one month is 28 Feb,
    so a one month span starting 31 Jan ends 27 Feb. Documented because the
    alternative, silently extending to the end of February, would make the
    span longer than the months asked for.
    """
    total = (d.year * 12 + d.month - 1) + n
    y, m = divmod(total, 12)
    m += 1
    last = (date(y + (m == 12), m % 12 + 1, 1) - timedelta(days=1)).day
    return date(y, m, min(d.day, last))


def _anniversary(birth: date, year: int) -> date:
    """The birthday in a given year, 29 Feb falling back to 28 Feb."""
    try:
        return date(year, birth.month, birth.day)
    except ValueError:
        return date(year, 2, 28)


def _birthdays_in(birth: date, start: date, end: date) -> list[date]:
    out = []
    for y in range(start.year, end.year + 2):
        b = _anniversary(birth, y)
        if start < b <= end:
            out.append(b)
    return sorted(out)


# ── layers that need no chart ──────────────────────────────────────────

def numbers_ahead(birth: date, start: date, end: date) -> dict:
    """
    Personal year, personal month and pinnacle across the span. The personal
    year runs birthday to birthday, so a twelve month span almost always
    contains a change of year, and that date is the most useful single date
    in the whole payload.
    """
    turns = _birthdays_in(birth, start, end)
    segs, cursor = [], start
    for b in turns + [end]:
        segs.append({"number": personal_year(birth, cursor),
                     "start": cursor.isoformat(),
                     "end": (b - timedelta(days=1)).isoformat() if b != end
                            else end.isoformat()})
        cursor = b
    months, m = [], start.replace(day=1)
    while m <= end:
        months.append({"month": m.strftime("%Y-%m"),
                       "number": personal_month(birth, m),
                       "personal_year": personal_year(birth, m)})
        m = _next_month(m)

    nums, ages, chal = pinnacle_numbers(birth), pinnacle_ages(birth), challenge_numbers(birth)
    idx = current_pinnacle(birth, start)
    pins = []
    for i in range(4):
        a0, a1 = ages[i]
        pins.append({"index": i + 1, "number": nums[i], "challenge": chal[i],
                     "start_age": a0, "end_age": a1,
                     "start": _anniversary(birth, birth.year + a0).isoformat(),
                     "end": _anniversary(birth, birth.year + a1).isoformat() if a1 else None})
    change = None
    for p in pins:
        if p["end"] and start <= date.fromisoformat(p["end"]) <= end:
            change = {"date": p["end"], "from_number": p["number"],
                      "to_number": pins[p["index"]]["number"],
                      "from_challenge": p["challenge"],
                      "to_challenge": pins[p["index"]]["challenge"]}
    return {
        "life_path": life_path(birth),
        "birthday_number": birthday_number(birth),
        "personal_year_segments": segs,
        "personal_months": months,
        "current_pinnacle_index": idx + 1,
        "pinnacles": pins,
        "pinnacle_change_in_span": change,
    }


# ── Lord of the Year (tropical) ────────────────────────────────────────

def lord_of_year_segments(birth: date, start: date, end: date,
                          chart=None) -> list[dict]:
    """
    One segment per profected year touching the span. The profected house is
    age arithmetic and always known; everything else here needs the chart,
    and `chart=None` is how an unknown birth time reaches this function.
    """
    out = []
    bounds = [start] + _birthdays_in(birth, start, end)
    for i, seg_start in enumerate(bounds):
        seg_end = bounds[i + 1] - timedelta(days=1) if i + 1 < len(bounds) else end
        age = completed_age(birth, seg_start)
        house = (age % 12) + 1
        entry = {"from": seg_start.isoformat(), "to": seg_end.isoformat(),
                 "age": age, "profected_house": house,
                 "profected_sign": None, "lord_of_year": None,
                 "lord_house": None, "lord_sign": None, "lord_dignity": None}
        if chart is not None:
            asc_idx = int(chart.ascendant % 360 / 30)
            sign = sign_of((asc_idx + house - 1) * 30)
            lord = TRADITIONAL_RULERS[sign]
            entry["profected_sign"] = sign
            entry["lord_of_year"] = lord
            key = lord.lower()
            planet = chart.planets.get(key)
            if planet is not None:
                entry["lord_house"] = whole_sign_house_of(planet.longitude, chart.ascendant)
                entry["lord_sign"] = sign_of(planet.longitude)
                entry["lord_dignity"] = dignity(lord, planet.longitude)
                entry["lord_retrograde"] = planet.retrograde
        out.append(entry)
    return out


# ── dasha (sidereal) ───────────────────────────────────────────────────

def _dasha_label_at(moon_lon: float, birth: date, when: date) -> str | None:
    d = dasha_at(moon_lon, birth, when)
    return d.get("label")


def dasha_ahead(birth: date, start: date, end: date, *,
                hour_ut: float | None, year: int, month: int, day: int,
                utc_offset_hours: float = 0.0) -> dict:
    """
    Dasha changes across the span, withheld entirely unless the birth day
    agrees with itself.

    With a known time this is exact. With the time unknown the whole birth
    day is sampled and a boundary is reported only if every sample puts the
    same three lords on it, which in practice means the nakshatra was stable
    AND the balance at birth was close enough not to move the date. Usually
    nothing survives, and returning nothing is the correct answer.
    """
    if hour_ut is not None:
        moons = [sidereal_positions(year, month, day, hour_ut)["moon"].longitude]
        certain = True
    else:
        moons = [sidereal_positions(year, month, day, h - utc_offset_hours)["moon"].longitude
                 for h in LOCAL_SAMPLE_HOURS]
        certain = False

    nak_stable = len({rashi_of(m)[0] for m in moons}) == 1

    changes, cursor = [], start
    labels = [_dasha_label_at(moons[0], birth, start)]
    d = start
    while d <= end:
        lab = _dasha_label_at(moons[0], birth, d)
        if lab != labels[-1]:
            agreed = all(_dasha_label_at(m, birth, d) == lab
                         and _dasha_label_at(m, birth, d - timedelta(days=1)) != lab
                         for m in moons)
            if certain or agreed:
                changes.append({"date": d.isoformat(), "label": lab})
            labels.append(lab)
        d += timedelta(days=1)

    now_labels = {_dasha_label_at(m, birth, start) for m in moons}
    current = now_labels.pop() if len(now_labels) == 1 else None

    out = {"zodiac": "sidereal", "certain": certain,
           "current": current, "changes": changes}
    if not certain:
        out["moon_nakshatra_stable_across_birth_day"] = nak_stable
        out["withheld_reason"] = (
            None if current else
            "the birth time is unknown and the Moon moved far enough on the "
            "birth day to seed a different dasha clock, so no period can be "
            "named")
    return out


# ── slow transits ──────────────────────────────────────────────────────

def slow_transits(start: date, end: date, *, lagna: float | None) -> dict:
    """
    Sign ingresses for the slow bodies, plus the natal house they move
    through when the lagna is known.

    Sampled once a day at noon UT, which is also the honest resolution: a
    body that changes sign overnight is reported on the day the change is
    true, and no interpolation pretends to an hour nobody asked for.
    Retrograde re-entries appear as separate ingresses, because a planet
    that backs into the previous sign has genuinely returned to that theme.
    """
    bodies = {}
    for body in SLOW_BODIES:
        label = NODE_LABEL.get(body, body)
        rows, prev, d = [], None, start
        while d <= end:
            pos = sidereal_positions(d.year, d.month, d.day, 12.0)[body].longitude
            sign = rashi_of(pos)[0]
            house = whole_sign_house_from(pos, lagna) if lagna is not None else None
            key = (sign, house)
            if key != prev:
                rows.append({"date": d.isoformat(), "sign": sign,
                             "natal_house": house,
                             "first_sample": d == start})
                prev = key
            d += timedelta(days=1)
        bodies[label] = rows
        if body == "true_node":
            ketu, prev, d = [], None, start
            while d <= end:
                pos = (sidereal_positions(d.year, d.month, d.day, 12.0)[body].longitude
                       + 180.0) % 360
                sign = rashi_of(pos)[0]
                house = whole_sign_house_from(pos, lagna) if lagna is not None else None
                if (sign, house) != prev:
                    ketu.append({"date": d.isoformat(), "sign": sign,
                                 "natal_house": house, "first_sample": d == start})
                    prev = (sign, house)
                d += timedelta(days=1)
            bodies["ketu"] = ketu
    return {"zodiac": "sidereal", "houses_included": lagna is not None,
            "bodies": bodies}


# ── one timeline ───────────────────────────────────────────────────────

def build_timeline(numbers: dict, lords: list[dict], dasha: dict,
                   transits: dict) -> list[dict]:
    """
    Every dated change from every layer, merged and sorted. This is the part
    a caller cannot assemble from the pieces without re-deriving all the
    boundary logic, and it is what a year ahead page actually renders.

    `kind` is stable and machine-readable; `text` is plain words and carries
    no interpretation, only the fact.
    """
    ev = []
    for seg in numbers["personal_year_segments"][1:]:
        ev.append({"date": seg["start"], "kind": "personal_year",
                   "text": f"personal year {seg['number']} begins"})
    ch = numbers["pinnacle_change_in_span"]
    if ch:
        ev.append({"date": ch["date"], "kind": "pinnacle",
                   "text": f"pinnacle {ch['from_number']} ends and pinnacle "
                           f"{ch['to_number']} begins, challenge "
                           f"{ch['from_challenge']} becomes {ch['to_challenge']}"})
    for seg in lords[1:]:
        lord = seg["lord_of_year"]
        tail = (f", lord of the year {lord}" if lord else
                " (sign and lord withheld, birth time unknown)")
        ev.append({"date": seg["from"], "kind": "profection",
                   "text": f"profected house {seg['profected_house']}{tail}"})
    for c in dasha.get("changes", []):
        ev.append({"date": c["date"], "kind": "dasha",
                   "text": f"dasha period {c['label']} begins"})
    for body, rows in transits["bodies"].items():
        for r in rows:
            if r["first_sample"]:
                continue
            where = f", natal house {r['natal_house']}" if r["natal_house"] else ""
            ev.append({"date": r["date"], "kind": "transit",
                       "text": f"{body} enters {r['sign']}{where}"})
    return sorted(ev, key=lambda e: (e["date"], e["kind"]))


# ── the whole thing ────────────────────────────────────────────────────

def year_ahead(birth: date, *, year: int, month: int, day: int,
               hour_ut: float | None, lat: float | None, lon: float | None,
               utc_offset_hours: float = 0.0,
               start: date | None = None, months: int = 12) -> dict:
    """
    Assemble the span. `hour_ut=None` means the birth time is unknown, and
    every layer that needs it says so rather than quietly using noon.

    `year/month/day` are the UT date of birth, which can differ from the
    local calendar date the numerology and dasha clocks run on, so `birth`
    is passed separately and is always the local date.
    """
    start = start or date.today()
    end = _add_months(start, months) - timedelta(days=1)

    known = hour_ut is not None and lat is not None and lon is not None
    chart = calc_chart(year, month, day, hour_ut, lat, lon) if known else None
    lagna = None
    if known:
        lagna = sidereal_ascmc(year, month, day, hour_ut, lat, lon)[0]

    numbers = numbers_ahead(birth, start, end)
    lords = lord_of_year_segments(birth, start, end, chart)
    dash = dasha_ahead(birth, start, end, hour_ut=hour_ut,
                       year=year, month=month, day=day,
                       utc_offset_hours=utc_offset_hours)
    trans = slow_transits(start, end, lagna=lagna)

    withheld = []
    if not known:
        withheld.append("profected sign and Lord of the Year: the Ascendant "
                        "covers all 360 degrees in a day")
        withheld.append("natal houses for the transiting bodies: they are "
                        "counted from the lagna")
        if dash["current"] is None:
            withheld.append("every dasha period: the Moon moved far enough on "
                            "the birth day to seed a different clock")

    return {
        "span": {"start": start.isoformat(), "end": end.isoformat(),
                 "months": months},
        "birth_time_known": known,
        "numbers": {"zodiac": None, **numbers},
        "lord_of_year": {"zodiac": "tropical", "segments": lords},
        "dasha": dash,
        "slow_transits": trans,
        "timeline": build_timeline(numbers, lords, dash, trans),
        "withheld": withheld,
        "note": ("Numerology is date arithmetic and needs no birth time. The "
                 "Lord of the Year is read in the tropical zodiac because "
                 "profections are a tropical technique; the dasha and the "
                 "transits are read sidereally. Each section names its own "
                 "zodiac. Nothing here is computed from a noon chart: what "
                 "an unknown birth time makes unknowable is listed in "
                 "'withheld' instead."),
    }
