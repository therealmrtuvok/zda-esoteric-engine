"""
FastAPI service — thin JSON wrapper over the calculation modules.
Run with: uvicorn api.main:app --reload  (from the esoteric-engine/ root)
"""

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import RedirectResponse, JSONResponse
from pydantic import BaseModel, PrivateAttr, model_validator
from datetime import date as DateType, datetime, timedelta, timezone as dt_timezone
from zoneinfo import ZoneInfo

from src.ephemeris_core import calc_chart
from src.astrology import format_natal_chart
from src.human_design import compute_hd_chart, hd_chart_to_dict
from src.numerology import numerology_report, birthday_number
from src.divine_triangle import divine_triangle, compare_names
from src.pinnacles import pinnacles_report
from src.inclusion import inclusion_table, compare_inclusion
from src.degree_theory import chart_degree_theory
from src.time_window import astrology_window, human_design_window
from src import asteroids as asteroid_layer
from src.synastry import synastry_report
from src.house_rulers import house_rulers, ruler_summary
from src.year_ahead import year_ahead as _year_ahead
from src.vedic import vedic_chart
# NOTE: src/ashtakoota.py is deliberately NOT imported. It scores two
# charts from the Moon positions alone and reports a confident number,
# which is not a reading anyone can act on. Do not expose it without
# asking first.

app = FastAPI(title="ZDA Esoteric Engine", version="0.1.0")

# --- CORS -----------------------------------------------------------------
# Defaults to the ZDA origins + local dev. Override with ALLOWED_ORIGINS
# (comma-separated) in the host's env vars.
from fastapi.middleware.cors import CORSMiddleware

_DEFAULT_ORIGINS = [
    "https://zerodegreealchemy.com",
    "https://www.zerodegreealchemy.com",
    "http://localhost:5173",   # vite dev
    "http://localhost:8787",   # static preview
]
ALLOWED_ORIGINS = [
    o.strip() for o in
    os.environ.get("ALLOWED_ORIGINS", ",".join(_DEFAULT_ORIGINS)).split(",")
    if o.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "X-API-Key"],
)


# --- API key --------------------------------------------------------------
# If API_KEY is set in the environment, every endpoint except /health and the
# docs requires a matching X-API-Key header. Unset (local dev) = open.
API_KEY = os.environ.get("API_KEY")
_OPEN_PATHS = {"/health", "/", "/docs", "/openapi.json", "/redoc"}


# --- Rate limiting ---------------------------------------------------------
# A chart is a few hundred milliseconds of CPU. Without a cap, one script can
# keep the machine busy (and billable) indefinitely. In-memory and per-instance,
# which is the right size for this: it is a blunt abuse stop, not a quota system.
RATE_LIMIT_PER_MIN = int(os.environ.get("RATE_LIMIT_PER_MIN", "60"))
_hits: dict[str, list[float]] = {}


def _client_ip(request: Request) -> str:
    # Fly and Cloudflare both put the real client first in X-Forwarded-For.
    fwd = request.headers.get("X-Forwarded-For") or request.headers.get("Fly-Client-IP")
    if fwd:
        return fwd.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


@app.middleware("http")
async def require_api_key(request: Request, call_next):
    import time

    path = request.url.path
    if API_KEY and request.method != "OPTIONS" and path not in _OPEN_PATHS:
        if request.headers.get("X-API-Key") != API_KEY:
            return JSONResponse(status_code=401,
                                content={"detail": "invalid or missing X-API-Key"})

    if RATE_LIMIT_PER_MIN > 0 and request.method == "POST":
        now = time.monotonic()
        ip = _client_ip(request)
        window = [t for t in _hits.get(ip, []) if now - t < 60]
        if len(window) >= RATE_LIMIT_PER_MIN:
            retry = max(1, int(60 - (now - window[0])))
            return JSONResponse(
                status_code=429,
                headers={"Retry-After": str(retry)},
                content={"detail": f"rate limit: {RATE_LIMIT_PER_MIN} requests/minute"})
        window.append(now)
        _hits[ip] = window
        # keep the dict from growing without bound on a long-lived instance
        if len(_hits) > 10_000:
            for k in [k for k, v in _hits.items() if not v or now - v[-1] > 120]:
                _hits.pop(k, None)

    return await call_next(request)


class NatalRequest(BaseModel):
    """
    Birth data. Two accepted shapes:

    1. Explicit parts + numeric UTC offset (original):
       {"year":1961,"month":8,"day":4,"hour":19,"minute":24,
        "timezone_offset_hours":-10,"latitude":21.3069,"longitude":-157.8583}

    2. ISO strings + IANA zone (preferred for front-ends):
       {"birth_date":"1961-08-04","birth_time":"19:24",
        "timezone":"Pacific/Honolulu","latitude":21.3069,"longitude":-157.8583}

    Shape 2 is safer: the engine resolves the historical UTC offset from the
    tz database, so daylight saving on the birth date is handled correctly.
    Getting EDT vs EST wrong shifts the Ascendant by roughly 15 degrees.
    """
    year: int | None = None
    month: int | None = None
    day: int | None = None
    hour: int | None = None
    minute: int | None = None
    timezone_offset_hours: float | None = None
    latitude: float
    longitude: float

    # Alternate input form
    birth_date: str | None = None      # "YYYY-MM-DD"
    birth_time: str | None = None      # "HH:MM" (24h)
    timezone: str | None = None        # IANA, e.g. "America/Toronto"

    # False when the birth time is not known. The chart is then drawn at
    # local noon for display only, and every endpoint that can adds a
    # `time_window` saying which results hold all day and which depend on
    # the unknown time. Omitting the time entirely means the same thing.
    time_known: bool | None = None

    # Set while normalising, read by the endpoints. Private so a request
    # body cannot supply them.
    _time_known: bool = PrivateAttr(default=True)
    _clock_note: dict | None = PrivateAttr(default=None)
    _offset_explicit: bool = PrivateAttr(default=False)

    @model_validator(mode="after")
    def _normalise(self):
        # Recorded before anything below assigns the offset. An explicit
        # offset wins over the zone: it is how a record the tz database
        # gets wrong is corrected.
        self._offset_explicit = self.timezone_offset_hours is not None

        # Date/time strings → parts
        if self.birth_date:
            try:
                y, m, d = (int(p) for p in self.birth_date.split("-"))
            except ValueError:
                raise ValueError("birth_date must be YYYY-MM-DD")
            self.year, self.month, self.day = y, m, d
        if self.birth_time:
            try:
                hh, mm = (int(p) for p in self.birth_time.split(":")[:2])
            except ValueError:
                raise ValueError("birth_time must be HH:MM (24-hour)")
            self.hour, self.minute = hh, mm

        missing = [n for n in ("year", "month", "day")
                   if getattr(self, n) is None]
        if missing:
            raise ValueError(
                f"missing {', '.join(missing)} — supply either birth_date "
                f"('YYYY-MM-DD') or explicit year/month/day"
            )
        if self.time_known is False or self.hour is None:
            # Unknown birth time. Noon is a display convention, never a
            # claim: `_time_known` travels with the request so every
            # response can say so.
            self._time_known = False
            self.hour, self.minute = 12, 0
        elif self.minute is None:
            self.minute = 0

        # IANA zone → the UTC offset actually in force on that date
        if self.timezone_offset_hours is None:
            if not self.timezone:
                raise ValueError(
                    "supply either timezone_offset_hours (number) or "
                    "timezone (IANA name, e.g. 'America/Toronto')"
                )
            try:
                tz = ZoneInfo(self.timezone)
            except Exception:
                raise ValueError(f"unknown IANA timezone {self.timezone!r}")
            local = datetime(self.year, self.month, self.day,
                             self.hour, self.minute, tzinfo=tz)
            early = local.replace(fold=0).utcoffset()
            late = local.replace(fold=1).utcoffset()

            if self._time_known and early != late:
                # The clocks changed at this wall time. zoneinfo would
                # quietly pick one reading, and the two differ by an hour
                # of Ascendant. Tell the caller which is which.
                roundtrip = (local.replace(fold=0).astimezone(dt_timezone.utc)
                             .astimezone(tz).replace(tzinfo=None))
                if roundtrip != local.replace(tzinfo=None):
                    raise ValueError(
                        f"{self.birth_date or ''} {self.hour:02d}:{self.minute:02d} did not exist "
                        f"in {self.timezone}: the clocks moved forward past it. Check the "
                        "record, or send timezone_offset_hours explicitly")
                # fold=0 is the first occurrence, before the clocks went back.
                self._clock_note = {
                    "ambiguous": True,
                    "used_offset_hours": early.total_seconds() / 3600,
                    "other_offset_hours": late.total_seconds() / 3600,
                    "note": "This clock time happened twice. The first occurrence was used.",
                }
            self.timezone_offset_hours = early.total_seconds() / 3600

        return self


class NumerologyRequest(BaseModel):
    birth_year: int
    birth_month: int
    birth_day: int
    today_year: int | None = None
    today_month: int | None = None
    today_day: int | None = None
    # Name layers are optional. Without them the response is date-based only:
    # life path, personal cycles and pinnacles. Names are used to compute and
    # are never logged or stored.
    birth_name: str | None = None
    current_name: str | None = None


# ---------------------------------------------------------------------------
# Birth moment helpers shared by the natal and derived endpoints
# ---------------------------------------------------------------------------
def _birth_tz(req: NatalRequest):
    """The zone to read local clock times in: IANA if given, else the fixed offset."""
    if req.timezone and not _offset_overridden(req):
        return ZoneInfo(req.timezone)
    return dt_timezone(timedelta(hours=req.timezone_offset_hours))


def _offset_overridden(req: NatalRequest) -> bool:
    return req._offset_explicit


def _birth_day_window(req: NatalRequest) -> tuple[float, float]:
    """UT Julian days for the first and last minute of the local birth day."""
    from src.ephemeris_core import julian_day as _jd
    tz = _birth_tz(req)
    start = datetime(req.year, req.month, req.day, 0, 0, tzinfo=tz)
    # Next local midnight, so a 23 or 25 hour day around a clock change is
    # covered exactly.
    nxt = start.date() + timedelta(days=1)
    end = datetime(nxt.year, nxt.month, nxt.day, 0, 0, tzinfo=tz) - timedelta(minutes=1)

    def to_jd(dt):
        u = dt.astimezone(dt_timezone.utc)
        return _jd(u.year, u.month, u.day, u.hour + u.minute / 60 + u.second / 3600)

    return to_jd(start), to_jd(end)


def _jd_to_local(jd: float, tz) -> str:
    from src.ephemeris_core import jd_to_datetime_tuple as _rev
    y, m, d, h = _rev(jd)
    base = datetime(y, m, d, tzinfo=dt_timezone.utc) + timedelta(hours=h)
    # Round to the minute for display; precision is half a minute anyway.
    base = (base + timedelta(seconds=30)).replace(second=0, microsecond=0)
    return base.astimezone(tz).strftime("%Y-%m-%dT%H:%M")


def _localise(node, tz):
    """Replace every start_jd/end_jd pair in a window with local clock times."""
    if isinstance(node, dict):
        out = {}
        for k, v in node.items():
            if k == "start_jd":
                out["from_local"] = _jd_to_local(v, tz)
            elif k == "end_jd":
                out["to_local"] = _jd_to_local(v, tz)
            else:
                out[k] = _localise(v, tz)
        return out
    if isinstance(node, (list, tuple)):
        return [_localise(v, tz) for v in node]
    return node


def _birth_block(req: NatalRequest) -> dict:
    """What every chart response says about the moment it was drawn for."""
    block = {
        "time_known": req._time_known,
        "utc_offset_hours": req.timezone_offset_hours,
        "offset_source": "explicit" if (_offset_overridden(req) or not req.timezone) else "timezone",
        "timezone": req.timezone,
    }
    if not req._time_known:
        block["note"] = ("Birth time unknown. Drawn at local noon for display only. "
                         "See time_window for what depends on the time.")
    if req._clock_note:
        block["clock_change"] = req._clock_note
    return block


def _time_window(req: NatalRequest, builder) -> dict | None:
    if req._time_known:
        return None
    jd_start, jd_end = _birth_day_window(req)
    tz = _birth_tz(req)
    return {
        "from_local": _jd_to_local(jd_start, tz),
        "to_local": _jd_to_local(jd_end, tz),
        "precision_minutes": 1,
        "fields": _localise(builder(jd_start, jd_end), tz),
    }


def _hd_names(hd: dict) -> dict:
    """
    Display names for every gate and channel this chart touches, so a
    front end does not keep its own copy of the tables. Gate names are the
    classical I Ching hexagram names; channel names are ZDA's own.
    """
    from src.gate_names import gate_name
    from src.hd_meanings import CHANNEL_MEANINGS, channel_key
    gates = {a["gate"] for side in ("personality", "design") for a in hd[side].values()}
    return {
        "gates": {str(g): gate_name(g) for g in sorted(gates)},
        "channels": {f"{a}-{b}": CHANNEL_MEANINGS[channel_key(a, b)]["name"]
                     for a, b in hd["defined_channels"]},
    }


@app.get("/")
def root():
    return RedirectResponse(url="/docs")


@app.get("/health")
def health():
    """
    Liveness + an accuracy self-check. Recomputes the public reference chart
    (1961-08-05 05:24 UT, Honolulu — Rodden AA, see tests/) and compares against
    its known-correct Ascendant. A deploy where the ephemeris backend changed or
    data files went missing reports degraded here instead of silently serving
    wrong charts.
    """
    import swisseph as swe
    from src.ephemeris_core import _EPHE_PATH

    try:
        swe.set_ephe_path(_EPHE_PATH)
        jd = swe.julday(1961, 8, 5, 5 + 24 / 60)
        _r, flag = swe.calc_ut(jd, swe.SUN, swe.FLG_SWIEPH | swe.FLG_SPEED)
        backend = ("swiss-files" if flag & swe.FLG_SWIEPH
                   else "moshier-builtin" if flag & swe.FLG_MOSEPH
                   else f"unknown({flag})")

        chart = calc_chart(1961, 8, 5, 5 + 24 / 60, 21.3069, -157.8583)
        asc_err_arcmin = abs(chart.ascendant - 318.0518) * 60
        ok = asc_err_arcmin < 1.0
        return {
            "status": "ok" if ok else "degraded",
            "ephemeris_backend": backend,
            "reference_chart_asc_error_arcmin": round(asc_err_arcmin, 4),
            "accuracy_check": "pass" if ok else "FAIL",
        }
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"ephemeris unavailable: {e}")


@app.post("/natal/astrology")
def natal_astrology(req: NatalRequest):
    hour_ut = req.hour + req.minute / 60 - req.timezone_offset_hours
    try:
        chart = calc_chart(req.year, req.month, req.day, hour_ut,
                           req.latitude, req.longitude)
        out = format_natal_chart(chart)
        # "both" so every degree carries the traditional and the modern ruler,
        # spelled out wherever the two systems disagree.
        out["degree_theory"] = chart_degree_theory(chart, rulers="both")
        out["birth"] = _birth_block(req)
        window = _time_window(req, lambda s, e: astrology_window(
            s, e, req.latitude, req.longitude))
        if window:
            out["time_window"] = window
        return out
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/natal/human-design")
def natal_hd(req: NatalRequest):
    hour_ut = req.hour + req.minute / 60 - req.timezone_offset_hours
    try:
        hd = compute_hd_chart(req.year, req.month, req.day, hour_ut,
                              req.latitude, req.longitude)
        out = hd_chart_to_dict(hd)
        out["names"] = _hd_names(out)
        out["birth"] = _birth_block(req)
        window = _time_window(req, lambda s, e: human_design_window(
            s, e, req.latitude, req.longitude))
        if window:
            out["time_window"] = window
        return out
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/numerology")
def numerology(req: NumerologyRequest):
    """
    Date-based numerology always, name-based layers when a name is supplied.

    Pinnacles need only the birth date, so they are always present. The Divine
    Triangle and the inclusion table need a name. Supplying both a birth name
    and a current name adds the comparison, which is the only way to see a
    number that was carried at birth and lost in a name change.
    """
    birth = DateType(req.birth_year, req.birth_month, req.birth_day)
    today = None
    if req.today_year and req.today_month and req.today_day:
        today = DateType(req.today_year, req.today_month, req.today_day)

    # The date-based numbers stay at the top level. The daily worker and the
    # portal both read them there, and nesting them silently broke both.
    out = dict(numerology_report(birth, today))
    out["birthday"] = birthday_number(birth)
    out["pinnacles"] = pinnacles_report(birth, today or DateType.today())

    operative = req.current_name or req.birth_name
    if operative:
        dt = divine_triangle(operative, birth)
        out["divine_triangle"] = dt
        out["inclusion"] = inclusion_table(operative)
        out["operative_name"] = (
            "current_name" if req.current_name else "birth_name")
        # Aliases under the names the rest of the stack already uses. The
        # engine's internal vocabulary follows the Divine Triangle; the
        # portal's page was written against the commoner names.
        out["soul_urge"] = dt["soul"]
        out["expression"] = dt["path_of_destiny"]
        out["personality"] = dt["outer_personality"]
        out["maturity"] = dt["maturity"]
        out["karmic_lessons"] = dt["karmic_lessons"]
    if req.birth_name and req.current_name:
        out["name_change"] = {
            "triangle": compare_names(req.birth_name, req.current_name, birth),
            "inclusion": compare_inclusion(req.birth_name, req.current_name),
        }
    return out


# ---------------------------------------------------------------------------
# Derived chart endpoints (addendum Part 2)
# ---------------------------------------------------------------------------
from src.ephemeris_core import julian_day, jd_to_datetime_tuple
from src.astrology import longitude_to_sign_degree, planet_sign_str
from src.derived_charts import (
    progressed_positions, solar_return, lunar_return, annual_profection,
    synastry_aspects, composite_positions, transit_aspects_to_natal,
    completed_age, TROPICAL_YEAR, TRADITIONAL_RULERS,
)
from src.astrology import SIGNS, whole_sign_house
from src.ephemeris_core import find_next_crossing
from src.time_window import progressed_window, profection_window, transit_window
from src.hd_connection import connection_chart, hd_transit_overlay


class TargetDateRequest(NatalRequest):
    """
    A natal chart plus the date to derive against.

    Two accepted shapes, mirroring NatalRequest:

    1. Explicit parts:  {"target_year":2026,"target_month":8,"target_day":13}
    2. ISO string:      {"target_date":"2026-08-13"}

    Shape 2 exists because every front-end already holds the date as a
    string and splitting it into three integers at the call site is a
    step each client would otherwise repeat, and get wrong differently.

    The parts must therefore be Optional: an "after" validator cannot
    rescue a required field, since field validation has already failed
    by the time it runs.
    """
    target_year: int | None = None
    target_month: int | None = None
    target_day: int | None = None

    target_date: str | None = None      # "YYYY-MM-DD"

    @model_validator(mode="after")
    def _normalise_target(self):
        if self.target_date:
            try:
                y, m, d = (int(p) for p in self.target_date.split("-"))
            except ValueError:
                raise ValueError("target_date must be YYYY-MM-DD")
            self.target_year, self.target_month, self.target_day = y, m, d

        missing = [n for n in ("target_year", "target_month", "target_day")
                   if getattr(self, n) is None]
        if missing:
            raise ValueError(
                f"missing {', '.join(missing)} — supply either target_date "
                f"('YYYY-MM-DD') or explicit target_year/target_month/target_day"
            )
        return self


class PairRequest(BaseModel):
    person_a: NatalRequest
    person_b: NatalRequest


def _hour_ut(req: NatalRequest) -> float:
    return req.hour + req.minute / 60 - req.timezone_offset_hours


def _positions_dict(chart):
    return {name: {"longitude": p.longitude, "speed": p.speed,
                   "retrograde": p.retrograde}
            for name, p in chart.planets.items()}


def _label_positions(positions: dict) -> dict:
    out = {}
    for name, p in positions.items():
        sign, deg = longitude_to_sign_degree(p["longitude"])
        out[name] = {**p, "sign": sign, "degree_in_sign": round(deg, 3),
                     "display": planet_sign_str(p["longitude"],
                                                p.get("retrograde", False))}
    return out


def _jd_to_utc_str(jd: float) -> str:
    return _jd_to_local(jd, dt_timezone.utc)


def _jd_to_date_str(jd: float) -> str:
    y, m, d, _h = jd_to_datetime_tuple(jd)
    return f"{y:04d}-{m:02d}-{d:02d}"


@app.post("/progressions")
def progressions(req: TargetDateRequest):
    birth_jd = julian_day(req.year, req.month, req.day, _hour_ut(req))
    target_jd = julian_day(req.target_year, req.target_month, req.target_day, 12)
    prog = progressed_positions(birth_jd, target_jd)
    natal = calc_chart(req.year, req.month, req.day, _hour_ut(req),
                       req.latitude, req.longitude)

    positions = _label_positions(prog["positions"])
    for p in positions.values():
        p["natal_house_whole_sign"] = whole_sign_house(p["longitude"], natal.ascendant)

    # When the progressed Moon next changes sign, as a calendar date. The
    # crossing is found in progressed time, then mapped back day-for-a-year.
    moon_lon = prog["positions"]["moon"]["longitude"]
    boundary = (int(moon_lon // 30) + 1) * 30 % 360
    cross_jd = find_next_crossing("moon", boundary, prog["progressed_jd"],
                                  max_days=3, step_days=0.05)
    moon_next = {
        "sign": SIGNS[int(boundary // 30)],
        "date": _jd_to_date_str(birth_jd + (cross_jd - birth_jd) * TROPICAL_YEAR),
    }

    # The sky the progressed positions are read from: one day after birth
    # for each year of life. The target date is the date in the person's
    # life the chart describes; this is the date of the chart itself, and
    # front ends should show both rather than let one pass for the other.
    tz = _birth_tz(req)
    out = {
        "elapsed_years": round(prog["elapsed_years"], 3),
        "progressed_datetime_ut": _jd_to_utc_str(prog["progressed_jd"]),
        "progressed_datetime_local": _jd_to_local(prog["progressed_jd"], tz),
        "positions": positions,
        "aspects_to_natal": synastry_aspects(
            {"p_" + k: v for k, v in prog["positions"].items()},
            _positions_dict(natal)),
        "progressed_moon_next_sign": moon_next,
        "birth": _birth_block(req),
    }
    window = _time_window(req, lambda s, e: progressed_window(
        s, e, target_jd, req.latitude, req.longitude))
    if window:
        out["time_window"] = window
    return out


@app.post("/solar-return")
def solar_return_endpoint(req: TargetDateRequest):
    natal = calc_chart(req.year, req.month, req.day, _hour_ut(req),
                       req.latitude, req.longitude)
    return_jd, chart = solar_return(natal.planets["sun"].longitude,
                                    req.target_year, req.latitude, req.longitude,
                                    req.month, req.day)
    y, m, d, h = jd_to_datetime_tuple(return_jd)
    return {
        "return_datetime_ut": f"{y:04d}-{m:02d}-{d:02d} {int(h):02d}:{int(h%1*60):02d} UT",
        "chart": format_natal_chart(chart),
    }


@app.post("/lunar-return")
def lunar_return_endpoint(req: TargetDateRequest):
    natal = calc_chart(req.year, req.month, req.day, _hour_ut(req),
                       req.latitude, req.longitude)
    from_jd = julian_day(req.target_year, req.target_month, req.target_day, 0)
    return_jd, chart = lunar_return(natal.planets["moon"].longitude, from_jd,
                                    req.latitude, req.longitude)
    y, m, d, h = jd_to_datetime_tuple(return_jd)
    return {
        "return_datetime_ut": f"{y:04d}-{m:02d}-{d:02d} {int(h):02d}:{int(h%1*60):02d} UT",
        "chart": format_natal_chart(chart),
    }


def _birthday_in(birth: DateType, year: int) -> DateType:
    # A 29 February birthday falls on 28 February in common years.
    try:
        return birth.replace(year=year)
    except ValueError:
        return DateType(year, 2, 28)


@app.post("/profection")
def profection(req: TargetDateRequest):
    natal = calc_chart(req.year, req.month, req.day, _hour_ut(req),
                       req.latitude, req.longitude)
    birth = DateType(req.year, req.month, req.day)
    target = DateType(req.target_year, req.target_month, req.target_day)
    if target < birth:
        raise HTTPException(status_code=400, detail="target_date is before the birth date")

    out = annual_profection(natal.ascendant, birth, target)
    age = out["age"]
    out["year_start"] = _birthday_in(birth, birth.year + age).isoformat()
    out["year_end"] = _birthday_in(birth, birth.year + age + 1).isoformat()

    # Where the Lord of the Year sits natally, and what lives in the
    # profected sign. Planet keys are lower case in the chart.
    lord_key = out["lord_of_year"].lower()
    lord = natal.planets[lord_key]
    sign, deg = longitude_to_sign_degree(lord.longitude)
    out["lord_natal"] = {
        "planet": lord_key, "sign": sign, "degree_in_sign": round(deg, 3),
        "display": planet_sign_str(lord.longitude, lord.retrograde),
        "house_whole_sign": whole_sign_house(lord.longitude, natal.ascendant),
        "retrograde": lord.retrograde,
    }
    out["natal_planets_in_profected_sign"] = sorted(
        n for n, p in natal.planets.items()
        if longitude_to_sign_degree(p.longitude)[0] == out["profected_sign"])

    asc_idx = int(natal.ascendant % 360 // 30)
    out["timeline"] = []
    for a in range(max(0, age - 6), age + 7):
        h = (a % 12) + 1
        sgn = SIGNS[(asc_idx + h - 1) % 12]
        out["timeline"].append({
            "age": a, "house": h, "sign": sgn, "lord": TRADITIONAL_RULERS[sgn],
            "start": _birthday_in(birth, birth.year + a).isoformat(),
            "current": a == age,
        })

    out["birth"] = _birth_block(req)
    window = _time_window(req, lambda s, e: profection_window(
        s, e, req.latitude, req.longitude, out["profected_house"]))
    if window:
        out["time_window"] = window
    return out


def _synastry_all_day(req: PairRequest, chart_a, chart_b) -> dict:
    """
    Comparison of two charts when at least one birth time is unknown.

    Only what held for the whole birth day. Nothing is drawn at noon and
    nothing is reported as probable: a contact that depends on the unknown
    time is absent, which is the only honest thing to say about it.

    What survives is decided per finding rather than by category. The
    angles never do, because they cover every degree in a day. The Moon
    sometimes does, when its twelve or thirteen degrees of travel all sit
    inside one orb. The Sun and the planets almost always do.
    """
    from src.synastry import stable_contacts, stable_house_overlay
    from src.time_window import (fixed_point_ranges, midpoint_ranges,
                                 point_ranges, stable_signs)

    a_known = req.person_a._time_known
    b_known = req.person_b._time_known

    def ranges(person, chart, known):
        if known:
            return fixed_point_ranges(chart)
        start, end = _birth_day_window(person)
        return point_ranges(start, end, person.latitude, person.longitude)

    ra = ranges(req.person_a, chart_a, a_known)
    rb = ranges(req.person_b, chart_b, b_known)

    contacts = stable_contacts(ra, rb)

    # Give what can be given. An Ascendant sign is knowable for whichever
    # person has a time, even when the comparison between the two is not.
    angles: dict = {}
    if a_known:
        angles["a_ascendant_sign"] = SIGNS[int(chart_a.ascendant % 360 // 30)]
    if b_known:
        angles["b_ascendant_sign"] = SIGNS[int(chart_b.ascendant % 360 // 30)]

    unknown = [n for n, k in (("person_a", a_known), ("person_b", b_known)) if not k]
    return {
        "signatures": [c for c in contacts if c["signature"]],
        "contacts": contacts,
        "angles": angles,
        "person_a_in_person_b_houses": stable_house_overlay(ra, rb["asc"]),
        "person_b_in_person_a_houses": stable_house_overlay(rb, ra["asc"]),
        "composite_positions": stable_signs(midpoint_ranges(ra, rb)),
        "time_window": {
            "all_day_only": True,
            "unknown_times": unknown,
            "person_a_time_known": a_known,
            "person_b_time_known": b_known,
            "orb_form": "orb_min and orb_max, not orb: with the time unknown "
                        "there is no single orb to quote.",
            "omitted": [
                "aspects (superseded by contacts, which carries the orb span)",
                "the house overlay read off an unknown Ascendant",
                "mutual_seventh and the Ascendant comparison",
            ],
            "disclaimer":
                "A birth time is missing, so this shows only what was true for "
                "the whole of that birth day. Nothing here was drawn at noon. "
                "The Ascendant moves through all twelve signs in a day, so the "
                "angles, the house overlays and anything about whose seventh "
                "house you sit in cannot be given at all, and are left out "
                "rather than guessed. The Moon moves about thirteen degrees, so "
                "its contacts appear only where they held the whole day. The "
                "Sun and the planets barely move, so what you see of them is "
                "solid. Add a birth time and the rest becomes available.",
        },
    }


@app.post("/synastry")
def synastry(req: PairRequest):
    a = calc_chart(req.person_a.year, req.person_a.month, req.person_a.day,
                   _hour_ut(req.person_a), req.person_a.latitude, req.person_a.longitude)
    b = calc_chart(req.person_b.year, req.person_b.month, req.person_b.day,
                   _hour_ut(req.person_b), req.person_b.latitude, req.person_b.longitude)

    # With a time missing, the noon chart is not a weaker answer, it is a
    # different person's chart. Everything time-dependent is withheld.
    if not (req.person_a._time_known and req.person_b._time_known):
        return _synastry_all_day(req, a, b)

    pa, pb = _positions_dict(a), _positions_dict(b)
    report = synastry_report(a, b)
    # "aspects" and "composite_positions" are the original contract and stay at
    # the top level untouched. Everything else is additive. The new keys come
    # from src/synastry.py, which sets the orb from the PAIR of bodies rather
    # than applying one flat value: a tight orb is right for asteroids and
    # wrong for the luminaries, where it discards a Sun-Moon conjunction at
    # 7 degrees. See ARCHITECTURE.md.
    return {
        "aspects": synastry_aspects(pa, pb),
        "composite_positions": _label_positions(composite_positions(pa, pb)),
        "signatures": report["signatures"],
        "contacts": report["contacts"],
        "angles": report["angles"],
        "person_a_in_person_b_houses": report["a_in_b_houses"],
        "person_b_in_person_a_houses": report["b_in_a_houses"],
    }


@app.post("/connection")
def connection(req: PairRequest):
    a = compute_hd_chart(req.person_a.year, req.person_a.month, req.person_a.day,
                         _hour_ut(req.person_a), req.person_a.latitude, req.person_a.longitude)
    b = compute_hd_chart(req.person_b.year, req.person_b.month, req.person_b.day,
                         _hour_ut(req.person_b), req.person_b.latitude, req.person_b.longitude)
    return connection_chart(a, b)


@app.post("/transits")
def transits(req: TargetDateRequest):
    natal = calc_chart(req.year, req.month, req.day, _hour_ut(req),
                       req.latitude, req.longitude)
    jd = julian_day(req.target_year, req.target_month, req.target_day, 12)
    astro = transit_aspects_to_natal(_positions_dict(natal), jd)
    hd = compute_hd_chart(req.year, req.month, req.day, _hour_ut(req),
                          req.latitude, req.longitude)
    overlay = hd_transit_overlay(hd, jd)
    transiting = _label_positions(astro["transiting"])
    for p in transiting.values():
        p["natal_house_whole_sign"] = whole_sign_house(p["longitude"], natal.ascendant)
    out = {
        "astrology": {
            "transiting": transiting,
            "aspects_to_natal": astro["aspects"],
        },
        "human_design": overlay,
        "birth": _birth_block(req),
    }
    window = _time_window(req, lambda s, e: transit_window(
        s, e, req.latitude, req.longitude, astro["transiting"]))
    if window:
        out["time_window"] = window
    return out


# ---------------------------------------------------------------------------
# Transit overlay + projection endpoints (addendum 2)
# ---------------------------------------------------------------------------
from src.hd_transit import transit_state, scan_channel_windows, ALL_BODIES, SLOW_BODIES


class TransitStateRequest(NatalRequest):
    target_year: int
    target_month: int
    target_day: int
    target_hour: int = 12
    target_minute: int = 0
    bodies: list[str] | None = None   # default: all bodies


class ProjectionRequest(NatalRequest):
    range_start_year: int
    range_start_month: int
    range_start_day: int
    range_end_year: int
    range_end_month: int
    range_end_day: int
    bodies: list[str] | None = None   # default: slow bodies only


@app.post("/transit-state")
def transit_state_endpoint(req: TransitStateRequest):
    hd = compute_hd_chart(req.year, req.month, req.day, _hour_ut(req),
                          req.latitude, req.longitude)
    jd = julian_day(req.target_year, req.target_month, req.target_day,
                    req.target_hour + req.target_minute / 60)
    state = transit_state(hd, jd, bodies=req.bodies)
    state["natal"] = {
        "type": hd.type_, "profile": hd.profile, "authority": hd.authority,
        "definition": hd.definition,
        "defined_channels": sorted(hd.defined_channels),
    }
    # per-gate natal source detail for two-color rendering
    return state


@app.post("/projection")
def projection(req: ProjectionRequest):
    hd = compute_hd_chart(req.year, req.month, req.day, _hour_ut(req),
                          req.latitude, req.longitude)
    jd_start = julian_day(req.range_start_year, req.range_start_month,
                          req.range_start_day, 12)
    jd_end = julian_day(req.range_end_year, req.range_end_month,
                        req.range_end_day, 12)
    if jd_end - jd_start > 366 * 12:
        raise HTTPException(status_code=400, detail="range too large (max 12 years)")
    windows = scan_channel_windows(hd, jd_start, jd_end, bodies=req.bodies)
    for w in windows:
        w.pop("start_jd", None)
        w.pop("end_jd", None)
    return {"windows": windows,
            "bodies": req.bodies or SLOW_BODIES}


# ---------------------------------------------------------------------------
# Interpretation layer — meaning attached to computed facts.
# Kept behind its own endpoint so the calculation endpoints stay pure data.
# ---------------------------------------------------------------------------
from src.interpretations import interpret_chart


@app.get("/meanings")
def meanings():
    """
    Every piece of reference copy the engine holds, keyed the way chart
    responses name things, so a front end can describe any type, authority,
    profile line, centre, definition, cross, variable, gate or channel
    without keeping its own copy of the text.

    Static, so callers should cache it. Behind the API key like everything
    else except /health.
    """
    from src import interpretations as i
    from src.gate_names import GATE_NAMES
    from src.hd_meanings import GATE_MEANINGS, CHANNEL_MEANINGS

    return {
        "human_design": {
            "types": i.TYPES,
            "authorities": i.AUTHORITIES,
            "definitions": i.DEFINITIONS,
            "lines": {str(n): {"name": name, "text": text} for n, (name, text) in i.LINES.items()},
            "centers": {
                name: {"label": i.CENTER_LABELS.get(name, name), "theme": theme,
                       "defined": defined, "open": open_}
                for name, (theme, defined, open_) in i.CENTERS.items()
            },
            "cross": {"frame": i.CROSS_FRAME, "angles": i.ANGLES, "quarters": i.QUARTERS},
            "variable": {"frame": i.VARIABLE_FRAME, "letters": i.VARIABLE_LETTERS},
            "gates": {
                str(g): {"name": GATE_NAMES.get(g), **GATE_MEANINGS.get(g, {})}
                for g in range(1, 65)
            },
            "channels": {
                f"{a}-{b}": {k: v for k, v in m.items()}
                for (a, b), m in CHANNEL_MEANINGS.items()
            },
        },
        "numerology": {
            "life_paths": {str(n): {"name": name, "text": text} for n, (name, text) in i.LIFE_PATHS.items()},
            "personal_years": {str(n): text for n, text in i.PERSONAL_YEARS.items()},
        },
    }


@app.post("/interpret")
def interpret(req: NatalRequest):
    """Full chart plus interpretation text, in one call."""
    hour_ut = req.hour + req.minute / 60 - req.timezone_offset_hours
    try:
        hd = hd_chart_to_dict(compute_hd_chart(
            req.year, req.month, req.day, hour_ut, req.latitude, req.longitude))
        num = numerology_report(DateType(req.year, req.month, req.day))
        return {
            "human_design": hd,
            "numerology": num,
            "interpretation": interpret_chart(human_design=hd, numerology=num),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ---------------------------------------------------------------------------
# Asteroid and sidereal endpoints
# ---------------------------------------------------------------------------
@app.post("/asteroids")
def asteroids(req: NatalRequest):
    """The closed asteroid set, with aspects to the natal chart.

    Bodies whose ephemeris file is not installed come back under
    "unavailable" rather than being dropped, so a caller can tell "not
    installed" apart from "formed no aspect". Run fetch_asteroid_ephe.sh to
    install them.
    """
    hour_ut = _hour_ut(req)
    try:
        chart = calc_chart(req.year, req.month, req.day, hour_ut,
                           req.latitude, req.longitude)
        jd = chart.julian_day
        data = asteroid_layer.asteroid_positions(jd)

        targets = {name: p.longitude for name, p in chart.planets.items()}
        targets["asc"] = chart.ascendant
        targets["mc"] = chart.mc
        targets["dsc"] = (chart.ascendant + 180) % 360

        positions = {}
        for name, body in data["positions"].items():
            sign, degree = longitude_to_sign_degree(body.longitude)
            meaning = asteroid_layer.meaning(name)
            positions[name] = {
                "longitude": round(body.longitude, 4),
                "sign": sign,
                "degree_in_sign": round(degree, 3),
                "retrograde": body.retrograde,
                "house": whole_sign_house(body.longitude, chart.ascendant),
                "display": planet_sign_str(body.longitude, body.retrograde),
                "title": meaning.title,
                "question": meaning.question,
                "gift": meaning.gift,
                "shadow": meaning.shadow,
            }

        return {
            "birth": _birth_block(req),
            "positions": positions,
            "unavailable": data["unavailable"],
            "aspects": asteroid_layer.asteroid_aspects(jd, targets),
            "max_orb": asteroid_layer.MAX_ORB,
            "note": ("A closed set of bodies with tight orbs. There are over "
                     "a million catalogued asteroids, so an open set with "
                     "planetary orbs would always find something."),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


class VedicRequest(NatalRequest):
    """Birth data plus an OPTIONAL date to read the dasha against.

    Not TargetDateRequest, which requires the date: the sidereal positions and
    nakshatras need only the birth moment, and forcing a caller who wants the
    chart alone to invent a target date would be a worse API. Left out, the
    dasha is reported as of today.
    """
    target_date: str | None = None

    def resolved_target(self) -> DateType | None:
        if not self.target_date:
            return None
        try:
            return DateType.fromisoformat(self.target_date)
        except ValueError as exc:
            raise ValueError(
                f"target_date must be YYYY-MM-DD, got {self.target_date!r}"
            ) from exc


@app.post("/vedic")
def vedic(req: VedicRequest):
    """Sidereal chart, nakshatras, and the Vimshottari dasha.

    The dasha is the reason this endpoint exists: a 120-year clock set at
    birth, which nothing else here provides. Positions alone are available
    from any ephemeris.

    The dasha runs from the LOCAL birth date, which can differ from the UT
    date the positions are computed for, so both are passed separately.
    """
    hour_ut = _hour_ut(req)
    # A malformed target_date is the caller's mistake, so it must surface as a
    # 400 rather than being swallowed by the 500 handler below.
    try:
        on_date = req.resolved_target()
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    try:
        birth_local = DateType(req.year, req.month, req.day)
        chart = vedic_chart(req.year, req.month, req.day, hour_ut,
                            req.latitude, req.longitude,
                            birth_date=birth_local, on_date=on_date)

        # Every house read through its lord, not just the occupied ones.
        # Most houses in most charts are empty, so a reading that only
        # covers the occupied ones is silent about most of a life. Added
        # additively: nothing above changes shape.
        lons = {name: p["longitude"] for name, p in chart["planets"].items()}
        rulers = house_rulers(chart["lagna"]["longitude"], lons)

        return {
            "birth": _birth_block(req),
            **chart,
            "house_rulers": rulers,
            "house_ruler_summary": ruler_summary(rulers),
            "note": ("Sidereal (Lahiri). The janma nakshatra is the most "
                     "birth-time-sensitive value in the chart: it seeds the "
                     "entire dasha timeline, so a few minutes of error can "
                     "move every date."),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


class YearAheadRequest(NatalRequest):
    """Birth data, plus an optional span. Defaults to 12 months from today."""
    start_date: str | None = None
    months: int = 12


@app.post("/year-ahead")
def year_ahead(req: YearAheadRequest):
    """The twelve months ahead, as one timeline.

    Composes five cycles that are already running, each read in the zodiac
    it belongs to: personal year and month, pinnacles, the Lord of the Year
    by profection (tropical), the Vimshottari dasha (sidereal), and the slow
    transits (sidereal). Every section names its own zodiac.

    The value over calling the five endpoints separately is the merged
    timeline: one sorted list of every dated change, which a caller cannot
    assemble without re-deriving all the boundary arithmetic.

    An unknown birth time does not thin this out evenly. Numerology needs
    only the date and survives untouched; the profected house is age
    arithmetic and survives; the Lord of the Year, the dasha and the natal
    houses of the transiting bodies do not, and are listed in `withheld`
    rather than computed from a noon chart.
    """
    if req.months < 1 or req.months > 60:
        raise HTTPException(status_code=400,
                            detail="months must be between 1 and 60")
    try:
        start = (DateType.fromisoformat(req.start_date)
                 if req.start_date else DateType.today())
    except ValueError:
        raise HTTPException(status_code=400,
                            detail="start_date must be YYYY-MM-DD")
    birth_local = DateType(req.year, req.month, req.day)
    if start < birth_local:
        raise HTTPException(status_code=400,
                            detail="start_date is before the birth date")
    try:
        out = _year_ahead(
            birth_local,
            year=req.year, month=req.month, day=req.day,
            hour_ut=_hour_ut(req) if req._time_known else None,
            lat=req.latitude if req._time_known else None,
            lon=req.longitude if req._time_known else None,
            utc_offset_hours=req.timezone_offset_hours or 0.0,
            start=start, months=req.months,
        )
        out["birth"] = _birth_block(req)
        return out
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
