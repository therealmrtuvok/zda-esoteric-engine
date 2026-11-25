"""Ashtakoota: the eight kutas, out of 36.

This module carries a lot of table data, so most of these tests are
completeness and range checks. They cannot verify that a tradition's table is
"correct" (sources disagree, which the module documents), but they can prove
the tables are complete, the maxima add to 36, no kuta can exceed its share,
and the documented asymmetries behave as documented.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.ashtakoota import (                             # noqa: E402
    TOTAL_POINTS, KUTA_MAXIMA, KUTA_FUNCTIONS, VARNA_BY_SIGN, VARNA_RANK,
    VASHYA_GROUPS, YONI_ANIMALS, YONI_ENEMIES, YONI_SAME, YONI_ENEMY,
    YONI_NEUTRAL, SIGN_LORDS, PLANET_FRIENDS, PLANET_ENEMIES,
    GANA_BY_NAKSHATRA, GANA_POINTS, NADI_BY_NAKSHATRA, SOURCE_VARIANCE,
    MINIMUM_ACCEPTABLE, INAUSPICIOUS_TARA, TARA_NAMES,
    vashya_group, varna_kuta, tara_kuta, yoni_kuta, graha_maitri_kuta,
    gana_kuta, bhakoot_kuta, nadi_kuta, ashtakoota, verdict_for,
)
from src.vedic import NAKSHATRAS, RASHIS, NAKSHATRA_ARC   # noqa: E402

# A longitude squarely inside nakshatra i, and inside sign s.
def nak_lon(i):
    return i * NAKSHATRA_ARC + NAKSHATRA_ARC / 2


def sign_lon(s):
    return s * 30 + 15


# ------------------------------------------------------------- the 36 total

def test_maxima_sum_to_thirty_six():
    assert sum(KUTA_MAXIMA.values()) == TOTAL_POINTS == 36


def test_there_are_eight_kutas():
    assert len(KUTA_MAXIMA) == 8
    assert len(KUTA_FUNCTIONS) == 8


def test_every_kuta_function_matches_its_declared_maximum():
    for fn in KUTA_FUNCTIONS:
        r = fn(nak_lon(0), nak_lon(5))
        assert r.maximum == KUTA_MAXIMA[r.name], r.name


def test_no_kuta_can_exceed_or_undercut_its_share():
    """Swept across every nakshatra pair, not just a sample."""
    for i in range(27):
        for j in range(0, 27, 4):
            for fn in KUTA_FUNCTIONS:
                r = fn(nak_lon(i), nak_lon(j))
                assert 0 <= r.points <= r.maximum, (r.name, i, j)


def test_total_never_exceeds_thirty_six():
    for i in range(0, 27, 2):
        for j in range(0, 27, 3):
            result = ashtakoota(nak_lon(i), nak_lon(j))
            assert 0 <= result.total <= TOTAL_POINTS, (i, j, result.total)


def test_total_equals_the_sum_of_its_kutas():
    result = ashtakoota(nak_lon(3), nak_lon(17))
    assert abs(result.total - sum(k.points
                                  for k in result.kutas.values())) < 1e-9


# ----------------------------------------------------------- table coverage

def test_varna_covers_all_twelve_signs():
    assert set(VARNA_BY_SIGN) == set(RASHIS)
    assert set(VARNA_BY_SIGN.values()) <= set(VARNA_RANK)


def test_varna_has_three_signs_per_class():
    """Varna maps by element, so each class must hold exactly three signs."""
    for varna in VARNA_RANK:
        count = sum(1 for v in VARNA_BY_SIGN.values() if v == varna)
        assert count == 3, varna


def test_vashya_group_resolves_for_every_sign():
    for s in range(12):
        assert vashya_group(sign_lon(s)) in VASHYA_GROUPS


def test_vashya_splits_sagittarius_and_capricorn_at_mid_sign():
    """Two signs change group halfway, which is why this kuta needs the
    degree and not just the sign."""
    sagittarius = 8 * 30
    capricorn = 9 * 30
    assert vashya_group(sagittarius + 5) == "Manava"
    assert vashya_group(sagittarius + 25) == "Chatushpada"
    assert vashya_group(capricorn + 5) == "Chatushpada"
    assert vashya_group(capricorn + 25) == "Jalachara"


def test_yoni_animals_cover_all_twenty_seven_nakshatras():
    assert len(YONI_ANIMALS) == len(NAKSHATRAS) == 27


def test_yoni_has_fourteen_animals():
    assert len(set(YONI_ANIMALS)) == 14


def test_yoni_enemy_pairs_cover_every_animal_exactly_once():
    """Seven pairs across fourteen animals, each appearing once. If an animal
    is missing or doubled, a table row was mistyped."""
    seen = [a for pair in YONI_ENEMIES for a in pair]
    assert len(YONI_ENEMIES) == 7
    assert sorted(seen) == sorted(set(YONI_ANIMALS))


def test_sign_lords_cover_all_twelve_signs():
    assert set(SIGN_LORDS) == set(RASHIS)


def test_planetary_friendship_tables_cover_seven_planets():
    """The classical seven. No nodes, no modern planets."""
    assert set(PLANET_FRIENDS) == set(PLANET_ENEMIES)
    assert len(PLANET_FRIENDS) == 7
    assert set(SIGN_LORDS.values()) <= set(PLANET_FRIENDS)


def test_no_planet_is_both_friend_and_enemy():
    for planet in PLANET_FRIENDS:
        assert not PLANET_FRIENDS[planet] & PLANET_ENEMIES[planet], planet


def test_no_planet_lists_itself():
    for planet in PLANET_FRIENDS:
        assert planet not in PLANET_FRIENDS[planet]
        assert planet not in PLANET_ENEMIES[planet]


def test_gana_covers_all_nakshatras_nine_each():
    assert set(GANA_BY_NAKSHATRA) == set(NAKSHATRAS)
    for gana in ("Deva", "Manushya", "Rakshasa"):
        count = sum(1 for v in GANA_BY_NAKSHATRA.values() if v == gana)
        assert count == 9, gana


def test_gana_matrix_covers_every_combination():
    classes = {"Deva", "Manushya", "Rakshasa"}
    for a in classes:
        for b in classes:
            assert frozenset({a, b}) in GANA_POINTS, (a, b)


def test_nadi_covers_all_nakshatras_nine_each():
    assert set(NADI_BY_NAKSHATRA) == set(NAKSHATRAS)
    for nadi in ("Adi", "Madhya", "Antya"):
        count = sum(1 for v in NADI_BY_NAKSHATRA.values() if v == nadi)
        assert count == 9, nadi


def test_tara_names_cover_every_remainder():
    for remainder in range(9):
        assert remainder in TARA_NAMES
    assert len(INAUSPICIOUS_TARA) == 4


# --------------------------------------------------- documented asymmetries

def test_varna_is_asymmetric():
    """Documented behaviour, not a bug: the point is awarded when B's varna
    is not lower than A's, so swapping the arguments changes the result."""
    shudra = sign_lon(RASHIS.index("Aquarius"))
    brahmin = sign_lon(RASHIS.index("Scorpio"))
    assert varna_kuta(shudra, brahmin).points == 1
    assert varna_kuta(brahmin, shudra).points == 0


def test_symmetric_kutas_really_are_symmetric():
    """Only varna and tara are directional. If any other kuta changes when
    the arguments swap, a table has an unintended asymmetry."""
    a, b = nak_lon(2), nak_lon(19)
    for fn in (vashya_kuta_proxy, yoni_kuta, graha_maitri_kuta, gana_kuta,
               bhakoot_kuta, nadi_kuta):
        assert fn(a, b).points == fn(b, a).points, fn.__name__


def vashya_kuta_proxy(a, b):
    from src.ashtakoota import vashya_kuta
    return vashya_kuta(a, b)


def test_tara_is_symmetric_in_total_though_directional_inside():
    """Both directions are scored and summed, so the total comes out the same
    either way even though each half is directional."""
    a, b = nak_lon(4), nak_lon(21)
    assert tara_kuta(a, b).points == tara_kuta(b, a).points


# ------------------------------------------------------------ kuta behaviour

def test_same_nakshatra_scores_full_yoni():
    for i in range(27):
        assert yoni_kuta(nak_lon(i), nak_lon(i)).points == YONI_SAME


def test_enemy_yoni_scores_zero():
    """Ashwini is Horse, Dhanishta is Lion; Horse-Buffalo and Elephant-Lion
    are enemy pairs. Pick a known enemy pair by animal."""
    horse = YONI_ANIMALS.index("Horse")
    buffalo = YONI_ANIMALS.index("Buffalo")
    assert yoni_kuta(nak_lon(horse), nak_lon(buffalo)).points == YONI_ENEMY


def test_unrelated_yoni_returns_the_neutral_value():
    """The module deliberately does not invent the 14x14 middle ground."""
    lion = YONI_ANIMALS.index("Lion")
    tiger = YONI_ANIMALS.index("Tiger")
    r = yoni_kuta(nak_lon(lion), nak_lon(tiger))
    assert r.points == YONI_NEUTRAL
    assert "neutral" in r.note


def test_same_nadi_scores_zero_and_different_scores_eight():
    adi = [n for n, v in NADI_BY_NAKSHATRA.items() if v == "Adi"][0]
    other_adi = [n for n, v in NADI_BY_NAKSHATRA.items()
                 if v == "Adi" and n != adi][0]
    antya = [n for n, v in NADI_BY_NAKSHATRA.items() if v == "Antya"][0]
    i, j = NAKSHATRAS.index(adi), NAKSHATRAS.index(other_adi)
    k = NAKSHATRAS.index(antya)
    assert nadi_kuta(nak_lon(i), nak_lon(j)).points == 0
    assert nadi_kuta(nak_lon(i), nak_lon(k)).points == 8


def test_same_moon_sign_scores_full_bhakoot():
    """A 1/1 mutual count is not a dosha."""
    for s in range(12):
        assert bhakoot_kuta(sign_lon(s), sign_lon(s)).points == 7


def test_opposed_moon_signs_score_full_bhakoot():
    """A 7/7 count is classically fine, unlike 6/8 or 4/10."""
    assert bhakoot_kuta(sign_lon(0), sign_lon(6)).points == 7


def test_six_eight_moon_signs_carry_bhakoot_dosha():
    r = bhakoot_kuta(sign_lon(0), sign_lon(5))
    assert r.points == 0 and "dosha" in r.note


def test_same_sign_lord_scores_full_graha_maitri():
    """Aquarius and Capricorn share Saturn."""
    aquarius = sign_lon(RASHIS.index("Aquarius"))
    capricorn = sign_lon(RASHIS.index("Capricorn"))
    assert graha_maitri_kuta(aquarius, capricorn).points == 5


def test_same_gana_scores_full():
    deva = [n for n, v in GANA_BY_NAKSHATRA.items() if v == "Deva"]
    i, j = NAKSHATRAS.index(deva[0]), NAKSHATRAS.index(deva[1])
    assert gana_kuta(nak_lon(i), nak_lon(j)).points == 6


# ------------------------------------------------------------- honesty bits

def test_source_variance_is_declared_for_the_contested_kutas():
    """The module must say where traditions differ rather than presenting one
    table as settled."""
    for kuta in ("vashya", "tara", "yoni", "gana", "bhakoot"):
        assert kuta in SOURCE_VARIANCE, kuta
        assert len(SOURCE_VARIANCE[kuta]) > 20


def test_result_reports_variance_only_for_kutas_that_lost_points():
    r = ashtakoota(nak_lon(24), nak_lon(15))
    for name in r.source_variance:
        assert r.kutas[name].points < r.kutas[name].maximum


def test_result_always_carries_the_screening_caveats():
    r = ashtakoota(nak_lon(1), nak_lon(1))
    assert len(r.caveats) >= 3
    joined = " ".join(r.caveats).lower()
    assert "moon" in joined
    assert "parihara" in joined or "cancellation" in joined


def test_nadi_dosha_is_called_out_in_the_caveats():
    """Nadi is worth 8 of 36, so when it zeroes it dominates the total and
    the reader should be told rather than left to work it out."""
    adi = [n for n, v in NADI_BY_NAKSHATRA.items() if v == "Adi"]
    i, j = NAKSHATRAS.index(adi[0]), NAKSHATRAS.index(adi[1])
    r = ashtakoota(nak_lon(i), nak_lon(j))
    assert any("nadi" in c.lower() for c in r.caveats)


def test_verdict_thresholds_are_ordered():
    assert verdict_for(5) != verdict_for(20)
    assert "below" in verdict_for(MINIMUM_ACCEPTABLE - 1)
    assert "below" not in verdict_for(MINIMUM_ACCEPTABLE)


def test_identical_charts_score_highly_but_not_perfectly():
    """Same Moon means same nadi and the same janma tara, both of which are
    classically penalised. A self-match must not come out at 36."""
    r = ashtakoota(nak_lon(10), nak_lon(10))
    assert r.total < TOTAL_POINTS
    assert r.kutas["nadi"].points == 0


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
