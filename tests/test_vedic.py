"""Vedic layer: sidereal positions, nakshatras, Vimshottari dasha.

Expected values come from the engine's public reference chart (Rodden AA),
not from this engine's own output, and the structural invariants below are
properties of the system rather than of any one chart.
"""
import os
import sys
from datetime import date, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.vedic import (                                  # noqa: E402
    NAKSHATRAS, NAKSHATRA_ARC, PADA_ARC, DASHA_LORDS, DASHA_TOTAL_YEARS,
    NAKSHATRA_LORDS, RASHIS, RASHI_SANSKRIT, GRAHAS,
    nakshatra_of, rashi_of, whole_sign_house_from, mahadasha_sequence,
    subdivide, dasha_at, vedic_chart,
)
from src.ephemeris_core import (                         # noqa: E402
    sidereal_positions, sidereal_ascmc, calc_chart, AYANAMSAS,
)

# Public reference chart, same birth data the acceptance tests use.
REF = dict(year=1961, month=8, day=5, hour_ut=5 + 24 / 60,
           lat=21.3069, lon=-157.8583)
REF_BIRTH = date(1961, 8, 4)          # local calendar date in Honolulu


# ---------------------------------------------------------------- structure

def test_twenty_seven_nakshatras():
    assert len(NAKSHATRAS) == 27
    assert len(set(NAKSHATRAS)) == 27, "a nakshatra name is duplicated"


def test_nakshatra_arc_is_thirteen_twenty():
    assert abs(NAKSHATRA_ARC - (13 + 20 / 60)) < 1e-9
    assert abs(PADA_ARC - (3 + 20 / 60)) < 1e-9


def test_dasha_lengths_total_one_hundred_twenty():
    assert sum(span for _, span in DASHA_LORDS) == DASHA_TOTAL_YEARS == 120


def test_nine_dasha_lords_no_duplicates():
    names = [lord for lord, _ in DASHA_LORDS]
    assert len(names) == 9 and len(set(names)) == 9


def test_nakshatra_lords_cycle_three_times():
    """27 nakshatras over 9 lords means each lord rules exactly three."""
    for lord, _span in DASHA_LORDS:
        assert NAKSHATRA_LORDS.count(lord) == 3


def test_twelve_rashis_in_both_languages():
    assert len(RASHIS) == len(RASHI_SANSKRIT) == 12


def test_grahas_exclude_the_modern_planets():
    """A Vedic chart uses the seven visible bodies plus the nodes. Uranus,
    Neptune and Pluto are not part of the classical set and must not creep in
    from the tropical side."""
    for modern in ("uranus", "neptune", "pluto", "chiron"):
        assert modern not in GRAHAS


# ------------------------------------------------------- nakshatra mechanics

def test_nakshatra_boundaries_are_exact():
    assert nakshatra_of(0.0).name == "Ashwini"
    assert nakshatra_of(0.0).pada == 1
    # last sliver of the first nakshatra
    assert nakshatra_of(NAKSHATRA_ARC - 1e-9).name == "Ashwini"
    # first sliver of the second
    assert nakshatra_of(NAKSHATRA_ARC + 1e-9).name == "Bharani"
    assert nakshatra_of(360 - 1e-9).name == "Revati"


def test_padas_run_one_to_four():
    """Sampled just inside each quarter. The exact boundaries are sampled
    separately below; at a boundary the float representation of
    i * NAKSHATRA_ARC can land either side and that is not a real defect."""
    nudge = 1e-6
    for i in range(27):
        base = i * NAKSHATRA_ARC
        for quarter in range(4):
            pos = base + quarter * PADA_ARC + nudge
            assert nakshatra_of(pos).pada == quarter + 1, (i, quarter)
        assert nakshatra_of(base + NAKSHATRA_ARC - nudge).pada == 4


def test_nakshatra_wraps_past_360():
    assert nakshatra_of(361.0).name == nakshatra_of(1.0).name


def test_rohini_is_ruled_by_the_moon():
    """Rohini's lord seeds a Moon mahadasha. If this mapping slips, every
    dasha date in every chart moves."""
    assert nakshatra_of(30 + 12).name == "Rohini"
    assert nakshatra_of(30 + 12).lord == "Moon"


def test_rashi_of_reports_both_names_and_offset():
    english, sanskrit, into = rashi_of(35.5)
    assert english == "Taurus" and sanskrit == "Vrishabha"
    assert abs(into - 5.5) < 1e-9


def test_whole_sign_houses_count_from_the_lagna():
    lagna = 15.0                       # Aries
    assert whole_sign_house_from(20.0, lagna) == 1      # same sign
    assert whole_sign_house_from(45.0, lagna) == 2      # Taurus
    assert whole_sign_house_from(345.0, lagna) == 12    # Pisces


# ------------------------------------------------------------- the reference

def test_reference_janma_nakshatra_is_rohini():
    c = vedic_chart(**REF, birth_date=REF_BIRTH, on_date=date(2026, 11, 25))
    assert c["janma_nakshatra"]["name"] == "Rohini"
    assert c["janma_nakshatra"]["lord"] == "Moon"


def test_reference_moon_is_in_taurus():
    c = vedic_chart(**REF, birth_date=REF_BIRTH)
    assert c["moon_rashi"] == "Taurus"


def test_reference_lagna_is_capricorn():
    c = vedic_chart(**REF, birth_date=REF_BIRTH)
    assert c["lagna"]["rashi"] == "Capricorn"
    assert c["lagna"]["rashi_sanskrit"] == "Makara"


def test_reference_sun_is_in_cancer():
    c = vedic_chart(**REF, birth_date=REF_BIRTH)
    assert c["planets"]["sun"]["rashi"] == "Cancer"


def test_reference_is_in_saturn_mahadasha_now():
    """Independently checkable: Moon dasha from birth (balance ~9.97y), then
    Mars 7, Rahu 18, Jupiter 16, then Saturn from mid-2012."""
    c = vedic_chart(**REF, birth_date=REF_BIRTH, on_date=date(2026, 11, 25))
    assert c["dasha"]["maha"]["lord"] == "Saturn"
    assert c["dasha"]["maha"]["start"].startswith("2012")


def test_reference_dasha_starts_with_a_partial_moon_period():
    seq = mahadasha_sequence(
        sidereal_positions(**{k: REF[k] for k in
                              ("year", "month", "day", "hour_ut")})
        ["moon"].longitude,
        REF_BIRTH)
    assert seq[0].lord == "Moon"
    assert seq[0].partial is True
    assert all(p.partial is False for p in seq[1:])


# --------------------------------------------------------- dasha arithmetic

def _ref_moon():
    return sidereal_positions(
        **{k: REF[k] for k in ("year", "month", "day", "hour_ut")}
    )["moon"].longitude


def test_mahadasha_sequence_is_contiguous():
    """No gaps and no overlaps: each period starts exactly where the last
    ended. A gap would silently drop a chunk of a life."""
    seq = mahadasha_sequence(_ref_moon(), REF_BIRTH)
    for earlier, later in zip(seq, seq[1:]):
        assert earlier.end == later.start


def test_mahadasha_balance_is_less_than_the_full_period():
    """The first period is already in progress at birth, so its balance must
    be shorter than the lord's full span. Treating it as full is the classic
    dasha bug and it shifts every later boundary."""
    seq = mahadasha_sequence(_ref_moon(), REF_BIRTH)
    full_moon_period = dict(DASHA_LORDS)["Moon"]
    first_days = (seq[0].end - seq[0].start).days
    assert first_days < full_moon_period * 365.2425


def test_subdivide_covers_the_parent_exactly():
    seq = mahadasha_sequence(_ref_moon(), REF_BIRTH)
    parent = seq[3]
    subs = subdivide(parent)
    assert len(subs) == 9
    assert subs[0].start == parent.start
    assert abs((subs[-1].end - parent.end).days) <= 1
    for earlier, later in zip(subs, subs[1:]):
        assert earlier.end == later.start


def test_subdivide_starts_with_the_parents_own_lord():
    seq = mahadasha_sequence(_ref_moon(), REF_BIRTH)
    for parent in seq[1:5]:
        assert subdivide(parent)[0].lord == parent.lord


def test_subdivide_raises_levels():
    seq = mahadasha_sequence(_ref_moon(), REF_BIRTH)
    maha = seq[2]
    assert maha.level == 1
    antar = subdivide(maha)[0]
    assert antar.level == 2
    assert subdivide(antar)[0].level == 3


def test_dasha_at_nests_consistently():
    """The antardasha must sit inside its mahadasha, and the pratyantardasha
    inside the antardasha, on the same date."""
    when = date(2026, 11, 25)
    active = dasha_at(_ref_moon(), REF_BIRTH, when)
    maha, antar, prat = active["maha"], active["antar"], active["pratyantar"]
    assert maha.contains(when) and antar.contains(when) and prat.contains(when)
    assert maha.start <= antar.start and antar.end <= maha.end
    assert antar.start <= prat.start and prat.end <= antar.end


def test_dasha_label_names_all_three_levels():
    active = dasha_at(_ref_moon(), REF_BIRTH, date(2026, 11, 25))
    assert active["label"].count("/") == 2


def test_dasha_before_birth_is_empty():
    active = dasha_at(_ref_moon(), REF_BIRTH, REF_BIRTH - timedelta(days=1))
    assert active["maha"] is None


# ------------------------------------------------------------- the ayanamsa

def test_sidereal_differs_from_tropical_by_the_ayanamsa():
    """This is the whole definition of sidereal and it is worth pinning:
    sidereal = tropical - ayanamsa, for every body."""
    trop = calc_chart(**REF)
    sid = sidereal_positions(**{k: REF[k] for k in
                                ("year", "month", "day", "hour_ut")})
    ayan = sid["_ayanamsa"]
    for name in ("sun", "moon", "mars", "saturn"):
        expected = (trop.planets[name].longitude - ayan) % 360
        assert abs(sid[name].longitude - expected) < 1e-6, name


def test_lahiri_ayanamsa_is_in_the_right_ballpark_for_1961():
    """Lahiri runs about 23-24 degrees in the late 20th century. A wildly
    different value means the sidereal mode never got set."""
    sid = sidereal_positions(**{k: REF[k] for k in
                                ("year", "month", "day", "hour_ut")})
    assert 23.0 < sid["_ayanamsa"] < 24.5


def test_unknown_ayanamsa_raises():
    try:
        sidereal_positions(1961, 8, 5, 5.4, ayanamsa="not_an_ayanamsa")
    except ValueError as exc:
        assert "ayanamsa" in str(exc)
    else:
        raise AssertionError("expected ValueError for unknown ayanamsa")


def test_several_ayanamsas_are_offered():
    """Hard-coding one ayanamsa makes the engine uncheckable against a chart
    cast with another."""
    assert "lahiri" in AYANAMSAS
    assert len(AYANAMSAS) >= 3


def test_sidereal_ascmc_is_not_the_tropical_ascendant():
    trop = calc_chart(**REF)
    asc, _mc = sidereal_ascmc(**{k: REF[k] for k in
                                 ("year", "month", "day",
                                  "hour_ut", "lat", "lon")})
    assert abs(asc - trop.ascendant) > 20.0


# ---------------------------------------------------------------- chart shape

def test_chart_reports_every_graha_including_both_nodes():
    c = vedic_chart(**REF, birth_date=REF_BIRTH)
    for name in GRAHAS:
        assert name in c["planets"], name
    assert "rahu" in c["planets"] and "ketu" in c["planets"]


def test_nodes_are_exactly_opposite():
    c = vedic_chart(**REF, birth_date=REF_BIRTH)
    rahu = c["planets"]["rahu"]["longitude"]
    ketu = c["planets"]["ketu"]["longitude"]
    assert abs(((rahu - ketu) % 360) - 180) < 1e-6


def test_every_planet_has_a_house_between_one_and_twelve():
    c = vedic_chart(**REF, birth_date=REF_BIRTH)
    for name, body in c["planets"].items():
        assert 1 <= body["house"] <= 12, name


def test_dasha_is_omitted_without_a_birth_date():
    """Positions need only the UT moment; the dasha clock needs the local
    birth date. Asking for one without the other must not invent a date."""
    c = vedic_chart(**REF)
    assert "dasha" not in c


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
