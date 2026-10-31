"""
Acceptance tests for unknown birth times, clock changes, and the additions
to the date-driven endpoints.

Reference chart: the public Rodden AA chart used across this suite,
4 Aug 1961 19:24 AHST, Honolulu. Nothing personal belongs in this file.

Assertion tiers, following test_fixtures.py:
  "expect"     independently checkable: timezone rules, published positions,
               house arithmetic.
  "invariant"  a property that must hold for any chart: the window always
               contains what the timed chart says, segments tile the day,
               boundaries sit where the value actually changes.

Endpoints are called directly rather than through TestClient, which would
drag httpx into the Docker build gate.
"""

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import random
from datetime import date

from api.main import (
    NatalRequest, TargetDateRequest,
    natal_astrology, natal_hd, progressions, profection, transits,
    _birth_day_window,
)
from src.ephemeris_core import julian_day, calc_chart_at_jd, jd_to_datetime_tuple
from src.astrology import SIGNS
from src.human_design import compute_hd_chart
from src.time_window import segments, astrology_window, human_design_window, MINUTE

HONOLULU = dict(latitude=21.3069, longitude=-157.8583, timezone="Pacific/Honolulu")
REF = dict(birth_date="1961-08-04", **HONOLULU)


def _segment_at(segs, local_hhmm):
    """The segment whose local span contains a wall clock time on the birth day."""
    for s in segs:
        if s["from_local"][11:] <= local_hhmm <= s["to_local"][11:]:
            return s
    raise AssertionError(f"no segment covers {local_hhmm}: {segs}")


# ── Unknown time: the window must contain the truth ────────────────────────

def test_unknown_time_is_declared_not_hidden():  # invariant
    out = natal_astrology(NatalRequest(**REF))
    assert out["birth"]["time_known"] is False
    assert "time_window" in out, "an untimed chart must carry its time window"
    timed = natal_astrology(NatalRequest(birth_time="19:24", **REF))
    assert timed["birth"]["time_known"] is True
    assert "time_window" not in timed


def test_explicit_time_known_false_ignores_a_supplied_time():  # invariant
    out = natal_astrology(NatalRequest(birth_time="19:24", time_known=False, **REF))
    assert out["birth"]["time_known"] is False
    assert "time_window" in out


def test_astrology_window_contains_the_timed_chart():  # invariant
    timed = natal_astrology(NatalRequest(birth_time="19:24", **REF))
    fields = natal_astrology(NatalRequest(**REF))["time_window"]["fields"]

    asc = _segment_at(fields["ascendant_sign"]["segments"], "19:24")
    assert asc["value"] == timed["ascendant"]["sign"] == "Aquarius", asc

    for name, row in timed["planets"].items():
        seg = _segment_at(fields["planets"][name]["sign"]["segments"], "19:24")
        assert seg["value"] == row["sign"], (name, seg, row["sign"])
        seg = _segment_at(fields["planets"][name]["house_whole_sign"]["segments"], "19:24")
        assert seg["value"] == row["house_whole_sign"], (name, seg, row)


def test_hd_window_contains_the_timed_chart():  # invariant
    timed = natal_hd(NatalRequest(birth_time="19:24", **REF))
    fields = natal_hd(NatalRequest(**REF))["time_window"]["fields"]
    for key in ("type", "authority", "profile", "definition", "incarnation_cross"):
        seg = _segment_at(fields[key]["segments"], "19:24")
        assert seg["value"] == timed[key], (key, seg["value"], timed[key])


def test_ascendant_moves_through_every_sign_in_a_day():  # expect
    # Away from the poles every sign rises once in 24 hours.
    fields = natal_astrology(NatalRequest(**REF))["time_window"]["fields"]
    assert set(fields["ascendant_sign"]["values"]) == set(SIGNS)
    assert fields["ascendant_sign"]["stable"] is False


def test_slow_planets_are_stable_and_the_moon_is_not_fixed():  # expect
    # Saturn was in Capricorn throughout August 1961 (published ephemeris).
    fields = natal_astrology(NatalRequest(**REF))["time_window"]["fields"]
    saturn = fields["planets"]["saturn"]["sign"]
    assert saturn["stable"] and saturn["values"] == ["Capricorn"], saturn
    moon_arc = fields["planets"]["moon"]["arc"]["arc_degrees"]
    assert 11.5 <= moon_arc <= 15.5, f"the Moon moves 12 to 15 degrees a day, got {moon_arc}"


def test_segments_tile_the_birth_day():  # invariant
    tw = natal_hd(NatalRequest(**REF))["time_window"]
    assert tw["from_local"] == "1961-08-04T00:00"
    assert tw["to_local"] == "1961-08-04T23:59"
    for key in ("type", "profile", "defined_channels"):
        segs = tw["fields"][key]["segments"]
        assert segs[0]["from_local"] == tw["from_local"]
        assert segs[-1]["to_local"] == tw["to_local"]
        for a, b in zip(segs, segs[1:]):
            assert a["to_local"] == b["from_local"], (key, a, b)
            assert a["value"] != b["value"], (key, a, b)


def test_boundaries_sit_where_the_value_changes():  # invariant
    start, end = _birth_day_window(NatalRequest(**REF))
    lat, lon = HONOLULU["latitude"], HONOLULU["longitude"]
    asc_sign = lambda jd: SIGNS[int(calc_chart_at_jd(jd, lat, lon).ascendant // 30)]
    segs = segments(asc_sign, start, end)
    for a, b in zip(segs, segs[1:]):
        edge = a["end_jd"]
        assert asc_sign(edge - MINUTE) == a["value"], a
        assert asc_sign(edge + MINUTE) == b["value"], b


def test_window_contains_truth_for_random_births():  # invariant
    rng = random.Random(20260914)
    for _ in range(12):
        y, m, d = rng.randint(1900, 2030), rng.randint(1, 12), rng.randint(1, 28)
        lat, lon = rng.uniform(-55, 60), rng.uniform(-180, 180)
        start = julian_day(y, m, d, 0)
        end = start + 1 - MINUTE
        truth_jd = start + rng.uniform(0, 1 - MINUTE)

        a = astrology_window(start, end, lat, lon)
        h = human_design_window(start, end, lat, lon)
        chart = calc_chart_at_jd(truth_jd, lat, lon)
        ty, tm, td, th = jd_to_datetime_tuple(truth_jd)
        hd = compute_hd_chart(ty, tm, td, th, lat, lon)

        def at(segs):
            return next(s["value"] for s in segs if s["start_jd"] <= truth_jd <= s["end_jd"])

        assert at(a["ascendant_sign"]["segments"]) == SIGNS[int(chart.ascendant // 30)]
        assert at(a["planets"]["moon"]["sign"]["segments"]) == SIGNS[int(chart.planets["moon"].longitude // 30)]
        assert at(h["type"]["segments"]) == hd.type_
        assert at(h["profile"]["segments"]) == hd.profile


# ── Clock changes ──────────────────────────────────────────────────────────

TORONTO = dict(latitude=43.6532, longitude=-79.3832, timezone="America/Toronto")


def test_a_skipped_clock_time_is_refused():  # expect
    # Clocks in Toronto went from 02:00 to 03:00 on 14 March 2021.
    try:
        NatalRequest(birth_date="2021-03-14", birth_time="02:30", **TORONTO)
    except ValueError as e:
        assert "did not exist" in str(e)
    else:
        raise AssertionError("02:30 on 14 March 2021 never happened in Toronto")


def test_a_repeated_clock_time_is_flagged():  # expect
    # Clocks in Toronto went from 02:00 back to 01:00 on 7 November 2021.
    req = NatalRequest(birth_date="2021-11-07", birth_time="01:30", **TORONTO)
    out = natal_astrology(req)
    note = out["birth"]["clock_change"]
    assert note["ambiguous"] is True
    assert note["used_offset_hours"] == -4 and note["other_offset_hours"] == -5
    assert out["birth"]["utc_offset_hours"] == -4


def test_an_ordinary_time_has_no_clock_note():  # expect
    out = natal_astrology(NatalRequest(birth_date="2021-07-01", birth_time="01:30", **TORONTO))
    assert "clock_change" not in out["birth"]
    assert out["birth"]["utc_offset_hours"] == -4   # EDT in July


def test_an_explicit_offset_wins_over_the_zone():  # expect
    req = NatalRequest(birth_date="2021-11-07", birth_time="01:30",
                       timezone_offset_hours=-5, **TORONTO)
    out = natal_astrology(req)
    assert out["birth"]["utc_offset_hours"] == -5
    assert out["birth"]["offset_source"] == "explicit"
    assert "clock_change" not in out["birth"]


def test_untimed_window_spans_a_25_hour_day():  # expect
    req = NatalRequest(birth_date="2021-11-07", **TORONTO)
    start, end = _birth_day_window(req)
    hours = (end - start) * 24
    assert abs(hours - (25 - 1 / 60)) < 0.01, f"7 Nov 2021 in Toronto ran 25 hours, got {hours:.3f}"


# ── Degree theory and derived endpoints ────────────────────────────────────

def test_natal_astrology_carries_degree_theory():  # expect
    out = natal_astrology(NatalRequest(birth_time="19:24", **REF))
    dt = out["degree_theory"]
    # Ascendant 18 deg 03 Aquarius: degree 18 is the sixth sign of the
    # second pass, Virgo.
    assert dt["Ascendant"]["degree"] == 18
    assert dt["Ascendant"]["degree_sign"] == "Virgo"
    assert set(out["planets"]) <= set(dt)


def test_hd_response_names_its_gates_and_channels():  # invariant
    out = natal_hd(NatalRequest(birth_time="19:24", **REF))
    gates = {a["gate"] for side in ("personality", "design") for a in out[side].values()}
    assert set(map(int, out["names"]["gates"])) == gates
    assert len(out["names"]["channels"]) == len(out["defined_channels"])
    for name in list(out["names"]["gates"].values()) + list(out["names"]["channels"].values()):
        assert name and "\u2014" not in name, name


def test_profection_additions():  # expect
    out = profection(TargetDateRequest(birth_time="19:24", target_date="2026-09-14", **REF))
    # Age 65 profects to the 6th house; Aquarius rising puts Cancer there.
    assert (out["age"], out["profected_house"], out["profected_sign"], out["lord_of_year"]) \
        == (65, 6, "Cancer", "Moon")
    assert (out["year_start"], out["year_end"]) == ("2026-08-04", "2027-08-04")
    assert out["lord_natal"]["planet"] == "moon" and out["lord_natal"]["sign"] == "Gemini"
    current = [t for t in out["timeline"] if t["current"]]
    assert len(current) == 1 and current[0]["house"] == 6
    houses = [t["house"] for t in out["timeline"]]
    for a, b in zip(houses, houses[1:]):
        assert b == a % 12 + 1


def test_profection_on_a_leap_day_birthday():  # expect
    out = profection(TargetDateRequest(birth_date="2000-02-29", birth_time="12:00",
                                       target_date="2026-06-01", **TORONTO))
    assert out["age"] == 26
    assert out["year_start"] == "2026-02-28"
    assert out["year_end"] == "2027-02-28"


def test_untimed_profection_knows_the_house_but_not_the_lord():  # invariant
    out = profection(TargetDateRequest(target_date="2026-09-14", **REF))
    assert out["profected_house"] == 6
    w = out["time_window"]["fields"]
    assert w["lord_of_year"]["stable"] is False
    seg = _segment_at(w["profected_sign"]["segments"], "19:24")
    assert seg["value"] == "Cancer"


def test_progressions_additions():  # invariant
    out = progressions(TargetDateRequest(birth_time="19:24", target_date="2026-09-14", **REF))
    moon = out["positions"]["moon"]
    assert 1 <= moon["natal_house_whole_sign"] <= 12
    nxt = out["progressed_moon_next_sign"]
    assert nxt["sign"] == SIGNS[(SIGNS.index(moon["sign"]) + 1) % 12]
    days = (date.fromisoformat(nxt["date"]) - date(2026, 9, 14)).days
    assert 0 < days < 365 * 3, f"progressed Moon changes sign every ~2.5 years, got {days} days"
    assert all(a["a"].startswith("p_") for a in out["aspects_to_natal"])


def test_progressions_report_the_date_of_the_progressed_sky():  # expect
    # Day for a year: at 65.11 years the progressed chart is the sky 65.11
    # days after 5 Aug 1961 05:24 UT, which is 9 October 1961 (UT), still
    # 8 October in Honolulu.
    out = progressions(TargetDateRequest(birth_time="19:24", target_date="2026-09-14", **REF))
    assert out["progressed_datetime_ut"].startswith("1961-10-09"), out["progressed_datetime_ut"]
    assert out["progressed_datetime_local"].startswith("1961-10-08"), out["progressed_datetime_local"]
    from datetime import datetime as _dt
    ut = _dt.fromisoformat(out["progressed_datetime_ut"])
    days = (ut - _dt(1961, 8, 5, 5, 24)).total_seconds() / 86400
    assert abs(days - out["elapsed_years"]) < 0.01, (days, out["elapsed_years"])


def test_untimed_transits_split_stable_from_time_dependent():  # invariant
    out = transits(TargetDateRequest(target_date="2026-09-14", **REF))
    w = out["time_window"]["fields"]
    assert w["aspects"]["stable"] and w["aspects"]["time_dependent"]
    assert out["birth"]["time_known"] is False


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    passed = failed = 0
    for t in tests:
        try:
            t()
            print(f"  PASS  {t.__name__}")
            passed += 1
        except AssertionError as e:
            print(f"  FAIL  {t.__name__}: {e}")
            failed += 1
    print(f"\n{passed}/{passed+failed} passed")
    sys.exit(0 if failed == 0 else 1)
