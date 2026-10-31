"""
Coverage tests for the reference copy served at /meanings.

The failure mode this engine keeps meeting is a mapping table silently
short an entry: a chart computes a value, and the text for it is missing,
so a front end shows nothing and nobody notices. So every value the
calculation layer CAN produce is enumerated from the rules themselves and
checked for copy, rather than trusting whatever the tables happen to hold.

House style is checked here too, since this text is shown to people.
"""

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import json
import random

from api.main import meanings
from src.hd_tables import AUTHORITY_ORDER, CHANNELS
from src.human_design import compute_hd_chart

M = meanings()
HD = M["human_design"]


def test_every_type_the_rules_can_produce_has_copy():
    for t in ("Generator", "ManifestingGenerator", "Manifestor", "Projector", "Reflector"):
        assert t in HD["types"], t
        assert HD["types"][t].get("summary"), t


def test_every_authority_the_rules_can_produce_has_copy():
    labels = [label for _, label in AUTHORITY_ORDER] + ["Lunar", "Mental / None"]
    for label in labels:
        assert label in HD["authorities"], label


def test_all_64_gates_and_36_channels_have_copy():
    assert len(HD["gates"]) == 64
    for g, entry in HD["gates"].items():
        assert entry["name"] and entry.get("theme") and entry.get("hanging"), g
    keys = {f"{min(a, b)}-{max(a, b)}" for a, b in CHANNELS}
    assert len(keys) == 36
    assert keys == set(HD["channels"]), keys ^ set(HD["channels"])


def test_lines_centres_definitions_cover_the_system():
    assert set(HD["lines"]) == {"1", "2", "3", "4", "5", "6"}
    assert set(HD["centers"]) == {"Head", "Ajna", "Throat", "G", "Heart", "Spleen", "SolarPlexus", "Sacral", "Root"}
    for d in ("Single Definition", "Split Definition", "Triple Split", "Quadruple Split", "No Definition"):
        assert d in HD["definitions"], d


def test_random_charts_never_hit_missing_copy():
    rng = random.Random(91)
    for _ in range(150):
        hd = compute_hd_chart(rng.randint(1920, 2030), rng.randint(1, 12), rng.randint(1, 28),
                              rng.uniform(0, 24), rng.uniform(-60, 65), rng.uniform(-180, 180))
        assert hd.type_ in HD["types"], hd.type_
        assert hd.authority in HD["authorities"], hd.authority
        assert hd.definition in HD["definitions"], hd.definition
        for part in hd.profile.split("/"):
            assert part in HD["lines"], hd.profile
        angle = next((a for a in HD["cross"]["angles"] if hd.incarnation_cross.startswith(a)), None)
        assert angle, hd.incarnation_cross


def test_house_style():
    text = json.dumps(M, ensure_ascii=False)
    assert "\u2014" not in text, "em dash in reference copy"
    for banned in ("BodyGraph", "Bodygraph", "Rave Mandala", "Rave Chart", "Jovian"):
        assert banned not in text, banned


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
