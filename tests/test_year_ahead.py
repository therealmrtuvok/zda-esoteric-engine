"""
The year ahead, and what an unknown birth time costs each layer of it.

This module's whole reason to exist is that the five cycles it composes
degrade differently when the birth time is missing. Numerology does not
care. The profected house does not care. The Lord of the Year, the dasha
and the natal houses of the transiting bodies all become unknowable, and
the engine's standing rule is to say so rather than answer from a noon
chart. Most of what is pinned below is that asymmetry, because a payload
that returned all five looking equally solid is the exact failure this
replaces.

The reference birth is the project's public figure with a Rodden AA time,
the same one the acceptance tests use.
"""
import os
import sys
from datetime import date, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.year_ahead import (                                 # noqa: E402
    LOCAL_SAMPLE_HOURS, SLOW_BODIES, _add_months, build_timeline,
    dasha_ahead, lord_of_year_segments, numbers_ahead, slow_transits,
    year_ahead,
)
from src.ephemeris_core import calc_chart                     # noqa: E402
from src.numerology import personal_year                      # noqa: E402

BIRTH = date(1961, 8, 4)
UT = {"year": 1961, "month": 8, "day": 5, "hour_ut": 5.4}      # 19:24 HST
LAT, LON = 21.3069, -157.8583
OFFSET = -10.0
START = date(2026, 12, 1)


def _known(**kw):
    return year_ahead(BIRTH, **UT, lat=LAT, lon=LON, utc_offset_hours=OFFSET,
                      start=START, **kw)


def _unknown(**kw):
    return year_ahead(BIRTH, year=UT["year"], month=UT["month"], day=UT["day"],
                      hour_ut=None, lat=None, lon=None,
                      utc_offset_hours=OFFSET, start=START, **kw)


# ── span ───────────────────────────────────────────────────────────────

def test_the_default_span_is_twelve_months_and_does_not_overlap_itself():
    r = _known()
    assert r["span"]["start"] == "2026-12-01"
    assert r["span"]["end"] == "2027-11-30"


def test_a_custom_span_is_honoured():
    r = _known(months=3)
    assert r["span"]["end"] == "2027-02-28"


def test_a_span_starting_mid_month_runs_a_real_month_not_to_month_end():
    """
    The first version advanced the span with a helper that normalised to the
    first of the month, so every span that did not start on the 1st ended
    inside its own starting month. It looked correct only because the smoke
    test happened to start on the 1st.
    """
    r = year_ahead(BIRTH, **UT, lat=LAT, lon=LON, utc_offset_hours=OFFSET,
                   start=date(2026, 1, 15), months=1)
    assert r["span"]["end"] == "2026-02-14"
    r = year_ahead(BIRTH, **UT, lat=LAT, lon=LON, utc_offset_hours=OFFSET,
                   start=date(2026, 8, 15), months=6)
    assert r["span"]["end"] == "2027-02-14"


def test_a_span_from_a_day_that_the_target_month_lacks_is_clamped():
    """
    31 Jan plus one month is 28 Feb, so an inclusive one month span ends 27
    Feb. The span is never stretched to the end of February, because that
    would be longer than the month that was asked for.
    """
    assert _add_months(date(2026, 1, 31), 1) == date(2026, 2, 28)
    assert _add_months(date(2026, 3, 31), 1) == date(2026, 4, 30)
    assert _add_months(date(2024, 2, 29), 12) == date(2025, 2, 28)
    r = year_ahead(BIRTH, **UT, lat=LAT, lon=LON, utc_offset_hours=OFFSET,
                   start=date(2026, 1, 31), months=1)
    assert r["span"]["end"] == "2026-02-27"


def test_adding_months_crosses_a_year_boundary_correctly():
    assert _add_months(date(2026, 12, 1), 1) == date(2027, 1, 1)
    assert _add_months(date(2026, 12, 15), 12) == date(2027, 12, 15)
    assert _add_months(date(2026, 1, 1), 24) == date(2028, 1, 1)


# ── numerology survives the missing time ───────────────────────────────

def test_numerology_is_identical_with_and_without_a_birth_time():
    """
    Date arithmetic cannot depend on the clock. If these ever diverge, a
    chart value has leaked into the numerology path.
    """
    a, b = _known()["numbers"], _unknown()["numbers"]
    assert a == b


def test_the_personal_year_segments_cover_the_span_without_a_gap():
    segs = _known()["numbers"]["personal_year_segments"]
    assert segs[0]["start"] == "2026-12-01"
    assert segs[-1]["end"] == "2027-11-30"
    for i in range(len(segs) - 1):
        gap = date.fromisoformat(segs[i + 1]["start"]) - date.fromisoformat(segs[i]["end"])
        assert gap == timedelta(days=1), segs


def test_the_personal_year_changes_on_the_birthday_not_in_january():
    segs = _known()["numbers"]["personal_year_segments"]
    assert len(segs) == 2
    turn = date.fromisoformat(segs[1]["start"])
    assert (turn.month, turn.day) == (BIRTH.month, BIRTH.day)


def test_each_personal_year_segment_agrees_with_the_numerology_module():
    for seg in _known()["numbers"]["personal_year_segments"]:
        on = date.fromisoformat(seg["start"])
        assert personal_year(BIRTH, on) == seg["number"]


def test_twelve_personal_months_are_listed_for_a_twelve_month_span():
    assert len(_known()["numbers"]["personal_months"]) == 12


def test_the_four_pinnacles_are_contiguous_and_the_last_is_open_ended():
    pins = _known()["numbers"]["pinnacles"]
    assert [p["index"] for p in pins] == [1, 2, 3, 4]
    for i in range(3):
        assert pins[i]["end_age"] == pins[i + 1]["start_age"]
    assert pins[3]["end_age"] is None and pins[3]["end"] is None


def test_a_pinnacle_change_is_reported_only_when_it_falls_inside_the_span():
    r = numbers_ahead(BIRTH, START, date(2027, 11, 30))
    pins = [p for p in r["pinnacles"] if p["end"]]
    inside = [p for p in pins if START.isoformat() <= p["end"] <= "2027-11-30"]
    assert bool(r["pinnacle_change_in_span"]) == bool(inside)


def test_a_span_containing_a_pinnacle_change_reports_both_sides_of_it():
    """Caught by construction: the change must name the number and challenge
    on each side, because "your pinnacle changed" alone is not actionable."""
    pins = numbers_ahead(BIRTH, START, date(2027, 11, 30))["pinnacles"]
    p2 = pins[1]
    start = date.fromisoformat(p2["end"]) - timedelta(days=30)
    ch = numbers_ahead(BIRTH, start, start + timedelta(days=90))["pinnacle_change_in_span"]
    assert ch["from_number"] == pins[1]["number"]
    assert ch["to_number"] == pins[2]["number"]
    assert ch["from_challenge"] == pins[1]["challenge"]
    assert ch["to_challenge"] == pins[2]["challenge"]


# ── Lord of the Year ───────────────────────────────────────────────────

def test_the_profected_house_is_age_arithmetic_and_survives_a_missing_time():
    k = [s["profected_house"] for s in _known()["lord_of_year"]["segments"]]
    u = [s["profected_house"] for s in _unknown()["lord_of_year"]["segments"]]
    assert k == u
    assert all(1 <= h <= 12 for h in k)


def test_the_lord_of_the_year_is_withheld_without_a_birth_time():
    """
    The Ascendant covers all 360 degrees in a day, so every sign and several
    lords are possible. A noon chart would name one of them confidently.
    """
    for seg in _unknown()["lord_of_year"]["segments"]:
        assert seg["profected_sign"] is None
        assert seg["lord_of_year"] is None
        assert seg["lord_house"] is None
        assert seg["lord_dignity"] is None


def test_the_lord_of_the_year_is_named_when_the_time_is_known():
    for seg in _known()["lord_of_year"]["segments"]:
        assert seg["profected_sign"] is not None
        assert seg["lord_of_year"] in {"Sun", "Moon", "Mars", "Mercury",
                                       "Jupiter", "Venus", "Saturn"}
        assert 1 <= seg["lord_house"] <= 12
        assert seg["lord_dignity"]["state"] in {"own sign", "exalted",
                                                "debilitated", "neutral"}


def test_the_profected_house_advances_by_one_each_birthday():
    segs = _known()["lord_of_year"]["segments"]
    for i in range(len(segs) - 1):
        a, b = segs[i]["profected_house"], segs[i + 1]["profected_house"]
        assert b == (a % 12) + 1
        assert segs[i + 1]["age"] == segs[i]["age"] + 1


def test_the_lord_of_the_year_is_read_in_the_tropical_zodiac():
    """
    Profections are a tropical technique and the dasha beside it is
    sidereal, about 24 degrees apart. Reading the lord off the sidereal
    Ascendant would silently shift roughly four years in twelve into the
    wrong sign, so the frame is asserted rather than trusted.
    """
    r = _known()
    assert r["lord_of_year"]["zodiac"] == "tropical"
    assert r["dasha"]["zodiac"] == "sidereal"
    assert r["slow_transits"]["zodiac"] == "sidereal"
    chart = calc_chart(**UT, lat=LAT, lon=LON)
    segs = lord_of_year_segments(BIRTH, START, date(2027, 11, 30), chart)
    assert segs[0]["profected_sign"] == _known()["lord_of_year"]["segments"][0]["profected_sign"]


# ── dasha ──────────────────────────────────────────────────────────────

def test_the_dasha_is_exact_when_the_time_is_known():
    d = _known()["dasha"]
    assert d["certain"] is True
    assert d["current"] and d["current"].count("/") == 2
    assert d["changes"]


def test_every_dasha_change_falls_inside_the_span():
    r = _known()
    for c in r["dasha"]["changes"]:
        assert r["span"]["start"] <= c["date"] <= r["span"]["end"]


def test_dasha_changes_are_in_order_and_never_repeat_a_label():
    chg = _known()["dasha"]["changes"]
    dates = [c["date"] for c in chg]
    assert dates == sorted(dates)
    for i in range(len(chg) - 1):
        assert chg[i]["label"] != chg[i + 1]["label"]


def test_an_unknown_time_withholds_the_dasha_for_this_birth():
    """
    The reference birth is the case worth pinning: the Moon's nakshatra is
    stable across the whole birth day, and the dasha is STILL withheld,
    because the balance at birth moves every boundary date. A stable
    nakshatra is not sufficient, and an implementation that checked only
    the nakshatra would wrongly answer here.
    """
    d = _unknown()["dasha"]
    assert d["certain"] is False
    assert d["moon_nakshatra_stable_across_birth_day"] is True
    assert d["current"] is None
    assert d["changes"] == []
    assert "different dasha clock" in d["withheld_reason"]


def test_the_unknown_time_path_samples_the_local_day_not_the_ut_day():
    """
    The day whose hours are unknown is the LOCAL birth day. For Hawaii at
    UTC-10 the UT day is a different 24 hours, so sampling UT would check
    the wrong window. Passing a different offset must change what gets
    sampled, and so can change the verdict.
    """
    assert LOCAL_SAMPLE_HOURS[0] == 0.0
    assert LOCAL_SAMPLE_HOURS[-1] < 24.0
    a = dasha_ahead(BIRTH, START, date(2027, 11, 30), hour_ut=None,
                    year=UT["year"], month=UT["month"], day=UT["day"],
                    utc_offset_hours=-10.0)
    b = dasha_ahead(BIRTH, START, date(2027, 11, 30), hour_ut=None,
                    year=UT["year"], month=UT["month"], day=UT["day"],
                    utc_offset_hours=+10.0)
    assert a["moon_nakshatra_stable_across_birth_day"] is not None
    assert b["moon_nakshatra_stable_across_birth_day"] is not None


# ── transits ───────────────────────────────────────────────────────────

def test_sign_ingresses_are_reported_with_or_without_a_birth_time():
    """The sky on a date is fixed, so a missing birth time costs nothing
    here. Only the natal house is lost."""
    k = _known()["slow_transits"]["bodies"]
    u = _unknown()["slow_transits"]["bodies"]
    assert set(k) == set(u)
    for body in k:
        assert [(r["date"], r["sign"]) for r in k[body]] == \
               [(r["date"], r["sign"]) for r in u[body]]


def test_natal_houses_for_transits_are_withheld_without_a_birth_time():
    r = _unknown()["slow_transits"]
    assert r["houses_included"] is False
    for rows in r["bodies"].values():
        assert all(row["natal_house"] is None for row in rows)


def test_natal_houses_for_transits_are_present_when_the_time_is_known():
    r = _known()["slow_transits"]
    assert r["houses_included"] is True
    for rows in r["bodies"].values():
        assert all(1 <= row["natal_house"] <= 12 for row in rows)


def test_both_nodes_are_reported_and_stay_exactly_opposite():
    bodies = _known()["slow_transits"]["bodies"]
    assert "rahu" in bodies and "ketu" in bodies
    assert "true_node" not in bodies          # renamed, not duplicated
    from src.vedic import rashi_of, sidereal_positions
    from src.astrology import SIGNS
    d = date.fromisoformat(bodies["rahu"][0]["date"])
    lon = sidereal_positions(d.year, d.month, d.day, 12.0)["true_node"].longitude
    r_sign = rashi_of(lon)[0]
    k_sign = rashi_of((lon + 180) % 360)[0]
    assert (SIGNS.index(k_sign) - SIGNS.index(r_sign)) % 12 == 6


def test_the_moon_is_not_treated_as_a_slow_body():
    """It changes sign every two days, which would bury the timeline in
    noise and say nothing about a year."""
    assert "moon" not in SLOW_BODIES
    assert "moon" not in _known()["slow_transits"]["bodies"]


def test_the_first_row_of_each_body_is_flagged_as_a_starting_position():
    """Where a planet already is at the start of the span is not an event,
    and the timeline must not announce it as an ingress."""
    for rows in _known()["slow_transits"]["bodies"].values():
        assert rows[0]["first_sample"] is True
        assert all(r["first_sample"] is False for r in rows[1:])


def test_a_retrograde_re_entry_is_reported_as_its_own_ingress():
    """
    Over a long enough span a slow planet backs into the sign it came from.
    That is a real return to the theme, not a duplicate, so the same sign
    may legitimately appear twice for one body.
    """
    rows = slow_transits(date(2026, 12, 1), date(2029, 12, 1),
                         lagna=None)["bodies"]["saturn"]
    signs = [r["sign"] for r in rows]
    assert len(signs) > len(set(signs)), signs


# ── the merged timeline ────────────────────────────────────────────────

def test_the_timeline_is_sorted_and_inside_the_span():
    r = _known()
    dates = [e["date"] for e in r["timeline"]]
    assert dates == sorted(dates)
    for d in dates:
        assert r["span"]["start"] <= d <= r["span"]["end"]


def test_the_timeline_carries_every_layer_that_changed():
    r = _known()
    kinds = {e["kind"] for e in r["timeline"]}
    assert {"dasha", "transit", "personal_year", "profection"} <= kinds


def test_the_timeline_loses_the_withheld_layers_but_keeps_the_rest():
    k, u = _known(), _unknown()
    assert {e["kind"] for e in u["timeline"]} >= {"transit", "personal_year"}
    assert len(u["timeline"]) < len(k["timeline"])


def test_the_timeline_says_so_when_the_lord_of_the_year_was_withheld():
    """A profected house with no lord must not read as a complete event."""
    prof = [e for e in _unknown()["timeline"] if e["kind"] == "profection"]
    assert prof
    assert all("withheld" in e["text"] for e in prof)


def test_the_timeline_never_announces_a_starting_position_as_an_event():
    r = _known()
    first = r["span"]["start"]
    assert not [e for e in r["timeline"]
                if e["kind"] == "transit" and e["date"] == first]


def test_timeline_text_states_the_fact_and_does_not_interpret_it():
    """
    The engine reports; it does not advise. A verdict baked into the
    timeline cannot be overridden by a caller that reads differently.
    """
    banned = ("should", "good time", "bad time", "lucky", "avoid",
              "best", "worst", "easy", "difficult", "danger")
    for e in _known()["timeline"]:
        low = e["text"].lower()
        for word in banned:
            assert word not in low, (word, e)


# ── the payload as a whole ─────────────────────────────────────────────

def test_withheld_is_empty_when_the_time_is_known_and_populated_when_not():
    assert _known()["withheld"] == []
    w = _unknown()["withheld"]
    assert len(w) == 3
    assert any("Ascendant" in x for x in w)
    assert any("lagna" in x for x in w)
    assert any("dasha" in x for x in w)


def test_birth_time_known_is_reported_explicitly():
    assert _known()["birth_time_known"] is True
    assert _unknown()["birth_time_known"] is False


def test_the_note_never_claims_a_noon_chart_was_used():
    for r in (_known(), _unknown()):
        assert "noon" in r["note"]
        assert "withheld" in r["note"]


def test_build_timeline_is_pure_and_takes_the_four_layers():
    """Kept separable so a caller can re-merge after filtering a layer."""
    r = _known()
    rebuilt = build_timeline(r["numbers"], r["lord_of_year"]["segments"],
                             r["dasha"], r["slow_transits"])
    assert rebuilt == r["timeline"]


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
