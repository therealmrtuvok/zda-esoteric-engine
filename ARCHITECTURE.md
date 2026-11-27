# ZDA Esoteric Engine — architecture handoff

Paste this into a new session before touching the engine.

**Repo:** `~/Documents/ZDA/Code/esoteric-engine`
**Public:** `github.com/therealmrtuvok/zda-esoteric-engine`
**Deployed:** `https://zda-esoteric-engine.fly.dev`
**Licence:** AGPL v3. Non-negotiable, see "Licence" below.

A calculation core for astrology, Human Design and numerology on one shared
source of planetary positions. Python + FastAPI. ~4,900 lines.

---

## The one architectural rule

**Only `src/ephemeris_core.py` imports `swisseph`. Nothing else. Ever.**

Every other module consumes its output. This is what makes the engine testable,
what makes the Skyfield escape hatch possible, and what keeps the AGPL surface
in one file.

## Design principle

The astronomy is never the risk, it is exact. **Every bug lives in a mapping
table.** So the rules are independently re-implemented in `tests/invariants.py`,
and the engine is validated against externally-sourced charts, so it cannot
confirm its own mistakes.

---

## Module map

```
src/
  ephemeris_core.py   positions, speeds, houses, Asc/MC, JD helpers, crossing search
  astrology.py        signs, Whole Sign + Placidus houses, aspects, formatting
  degree_theory.py    each whole degree read as a sign in its own right
  hd_tables.py        gate wheel, 36 channels, 9 centres, type/authority/definition rules
  human_design.py     Design date (88 deg solar arc), activations, full chart
  crosses.py          all 192 named incarnation crosses
  gate_names.py       64 classical I Ching hexagram names
  numerology.py       life path, personal year/month/day  (no ephemeris at all)
  derived_charts.py   progressions, solar/lunar returns, profections, synastry,
                      composite, transit-to-natal
  hd_connection.py    partnership charts + transit overlay
  hd_transit.py       transit merge state + multi-year channel-activation timeline
  interpretations.py  pure text tables. Reads finished output, never alters a chart.
  gate_names.py       classical I Ching hexagram names for all 64 gates
  sky_events.py       stations, lunations, eclipses, ingresses, transit-to-natal
                      aspect windows with every exact pass dated
  hd_meanings.py      copy for all 36 channels and all 64 gates, including the
                      hanging-gate frame. Centres are derived from hd_tables,
                      never restated
  numerology_meanings.py  personal month and personal day copy, master numbers
                      included
  number_core.py      one source of truth for number meanings; contexts apply a
                      vector to a number rather than restating its theme
  inclusion.py        name letter distribution vs expected occurrence, weighted
                      by how rare a missing number actually is
  asteroids.py        a CLOSED set of 11 small bodies, tight orbs, gift+shadow
  vedic.py            sidereal positions, 27 nakshatras with padas, and the
                      Vimshottari dasha: a 120-year clock set at birth
  synastry.py         chart comparison. Orb depends on WHICH bodies are being
                      compared, and the angles are included
  ashtakoota.py       the traditional 36-point Vedic compatibility score. Names
                      where sources disagree instead of picking one silently
  house_rulers.py     reads every house through the lord of its sign, so the
                      empty ones stop being silent. Emptiness and the lord's
                      dignity stay two separate facts
  year_ahead.py       composes five running cycles onto one dated timeline.
                      Each layer is read in its own zodiac and each loses a
                      different amount to an unknown birth time
api/main.py           FastAPI. 18 endpoints + /health. /ashtakoota is
                      deliberately absent, see below
tools/gen_design_chart.py   emits an id-addressable Design Chart SVG for data binding
tools/build_calendar.py     builds a personal energy calendar for a date range
tools/calendar-template.html  the calendar page, data inlined at build time
```

## Energy calendar

### Degree theory

`degree_theory.py` reads the whole degree number within a sign as a second
sign, cycling Aries to Pisces two and a half times across the 30 degrees.
A planet at Libra 22 is Libra expressed through a Capricorn degree.

Two conventions are deliberate and both have a test guarding them:

* **Truncate, never round.** Libra 22 deg 59 arcmin is the 22 degree, not the
  23. Rounding produces a Sagittarius degree instead of a Capricorn one, which
  is wrong and looks plausible, the worst combination.
* **0 degrees has no degree sign.** It has not accumulated a degree number, so
  it returns `None` rather than folding into 12 or 30. Anything tallying degree
  rulers has to skip the `None`, which the natal report already caught once.

Degree rulers use the traditional set, not the modern one, so they stay in the
same system as the profection and time lord work in `derived_charts.py`.

`tools/build_calendar.py` merges the three layers into one dataset and emits a
self-contained page. See `CALENDAR.md`.

The one thing to understand before touching it: a channel window is only
interesting when the person carries one gate and a transit supplies the other.
`hanging_gates()` computes the standing open questions, and each window records
`held_gate` and `supplied_gate` so the copy can name which half is theirs.
Windows where both halves come from transit are flagged `both_halves_supplied`
and are weather, not personal. Windows spanning most of the range are flagged
`standing` and reported once rather than on every day, because a slow planet
parked in a gate would otherwise mark all 242 cells.

## Key signatures

```python
from src.ephemeris_core import calc_chart, julian_day, find_next_crossing
from src.human_design import compute_hd_chart, hd_chart_to_dict
from src.hd_connection import connection_chart
from src.numerology import numerology_report

calc_chart(year, month, day, hour_ut, lat, lon)   -> ChartData
compute_hd_chart(year, month, day, hour_ut, lat, lon) -> HdChart
hd_chart_to_dict(chart)                           -> plain dict, JSON-safe
connection_chart(chart_a, chart_b)                -> composite channels + kinds
numerology_report(birth_date, on_date)            -> dict
find_next_crossing(body, target_lon, jd_from, jd_to) -> jd or None
```

### The gotcha that bites everyone

**`hour_ut` is UTC decimal hours, not local time.**

```python
# born 19:24 HST (UTC-10) in Honolulu, so 05:24 UT the next day
compute_hd_chart(1961, 8, 5, 5 + 24/60, 21.3069, -157.8583)
```

Getting EDT vs EST wrong shifts the Ascendant by roughly 15 degrees and can
change the Type. The API layer accepts an IANA `timezone` string and resolves
historical DST server-side; the Python layer does not, so convert yourself.

---

## The four bugs that already happened

Do not reintroduce these. Each produced a perfectly plausible chart, and each
was invisible on the primary reference chart.

| Bug | Why it hid |
|---|---|
| 34 channels in the table instead of 36 | reference chart activates no Gate 10 |
| Chiron included in HD activations | HD uses exactly 13 points; Chiron completed nothing on the reference chart |
| Every 4/6 profile got an unnamed cross | the 88 deg arc spans 15.64 gate-widths, so 4/6 lands 16 gates back while reference tables assume 15. Fixed by keying the lookup on (sun gate, angle), not the four-gate quartet |
| Personal year from the calendar year | it runs birthday to birthday, based on the year of the last birthday |
| Master numbers preserved inside the pinnacle inputs | changed 24.7% of all challenge sets; invisible unless you diff against a second implementation |
| `test_divine_triangle.py` defined 15 tests and ran none | no `__main__` block, so running it as a script exited 0 |
| Dasha sub-periods lost 5 days of their parent | `date + timedelta` truncates to whole days, so chaining additions compounded the error. Boundaries are now measured from a fixed anchor |
| One flat orb used for every body in synastry | the tight orb that is correct for asteroids discarded a Sun-Moon conjunction at 7 deg and Venus on the Descendant at 7 deg, so a chart loaded with partnership signatures read as having none. `synastry.py` now sets the orb from the pair and names the classic contacts so a wide canonical aspect cannot be filtered away |
| House overlay dropped the angles | one person's Ascendant in the other's 7th is the most direct partnership statement available and it was invisible. Caught by a reader who knew their own chart better than the filter did |
| Synastry answered an unknown birth time from the noon chart | every other endpoint reports a `time_window`; `/synastry` had none, so a noon chart's angles and house overlays came back looking as solid as a real one. The Ascendant covers all 360 deg in a day, so those are not weak findings, they are noise. `/synastry` now returns only contacts that held for the whole birth day and withholds the rest |
| `Venus on the Descendant` existed in one direction only | `a` is person A's body and `b` is person B's, so a signature without its mirror depends on argument order. B's Venus exactly on A's Descendant returned **no signatures at all** while the reverse returned it. The three Juno signatures had the same gap. The table is now asserted symmetric by test |
| Every axis signature was reported twice | `dsc` is always `asc` + 180, so "Venus conjunct the Descendant" and "Venus opposite the Ascendant" are one fact with one orb. Both were listed, so the headline signature list, which is what a reader reads first, was inflated. Each axis fact is now named once |
| The year ahead span was advanced with a month helper that normalises to the 1st | so every span that did not start on the 1st ended inside its own starting month. A 12 month request from mid-August returned a two week window. It looked correct because the smoke test started on the 1st, where the two are identical. Spans now advance by day-of-month with a documented clamp for months that lack the day |
| The unknown-time dasha sampled the UT birth day | the day whose hours are unknown is the LOCAL one. At UTC-10 that is a 10 hour error in which window gets checked, so the wrong 24 hours were being cleared as safe |
| `mutual_seventh` indexed `SIGNS` without `% 360` | an ascendant of exactly 360.0 raised IndexError, and a slightly negative one indexed backwards and returned Pisces. The wrong sign that looks like an answer is the worse half of this |

The 4/6 bug was found by the fuzz harness on its first run.

## Verification

**475 named tests across 25 files + a seeded 1,000-chart fuzz harness.**

- `tests/test_acceptance_*.py` — reference chart is a public figure with Rodden
  AA data, so expected values come from outside this engine. Angles agree with
  two published charts to under an arcminute
- `tests/test_fixtures.py` — 7 double-sourced celebrity charts covering all five
  Types, every definition class, and the Reflector zero-centres edge
- `tests/invariants.py` — independent re-implementation of type, authority and
  channel rules
- `tests/test_fuzz.py` — asserts every invariant across random valid births

```bash
python tests/test_fuzz.py             # FUZZ_N=1000 by default
FUZZ_N=200 python tests/test_fuzz.py  # quicker
```

**The Dockerfile runs the whole suite as a build gate.** A chart regression fails
the build rather than shipping.

## Unknown birth times

Every endpoint that can reports a `time_window`: with no birth time the
chart is drawn at local noon **for display only**, and the window says which
fields held all day and which depend on the missing time.

`/synastry` is stricter, because a comparison has no display-only reading.
With either time unknown it returns **only what held for the whole birth
day** and omits the rest, with a plain-words `disclaimer` saying so. Nothing
is reported as probable.

What survives is decided per contact by the ephemeris, not per body by a
rule:

| | travel in a day | result |
|---|---|---|
| angles | 360 deg | never survive, so no angle contact, no house overlay read off them, no `mutual_seventh` |
| Moon | ~13 deg | survives only where the whole arc stays inside the orb |
| Sun, planets | under 1 deg | almost always survive |

Each point enters as an interval of longitude rather than a value, and a
known birth time is simply a zero-width interval. `test_synastry_window.py`
pins that zero-width intervals reproduce the exact-time path exactly, so the
two cannot drift. Orbs come back as `orb_min`/`orb_max`: with the time
unknown there is no single orb to quote, and quoting one would be the same
invention as using noon.

The first version of this lived in the portal and marked uncertain Moon
contacts as uncertain while still showing them. That was wrong. A contact
that did not hold all day is not a weak finding, it is one that may not
exist, and the portal had no ephemeris to decide which. Hence the move here.

## Empty houses are not silent houses

Most houses in most charts hold no planet. A reading that discusses only the
occupied ones is therefore silent about most of a life, which is a gap in the
technique, not a fact about the person. `src/house_rulers.py` closes it: the
sign on the house gives its lord, and the lord's own house, sign, dignity and
retrograde state say how that area of life actually operates. Six of twelve
houses routing their lord into one house is the single most useful thing the
module surfaces, so `ruler_summary` reports it directly.

Whole-sign houses, traditional seven-planet rulerships. Rahu and Ketu occupy
and rule nothing, so a house holding only a node reports both `occupants` and
`node_only` rather than resolving a question the traditions disagree on.

Two restraints are deliberate and both are tested:

**"Empty means easier" is not encoded.** Empty tends toward fewer competing
agendas, but the lord's condition decides whether the area runs easily. An
empty house with a debilitated lord is quiet, not easy, and those are
different readings. The output gives a reader both halves and no verdict.

**Dignity precedence does not delete facts.** Mercury is the one classical
ruler that exalts in a sign it owns, so `state` reads `exalted` there while
`own_sign` stays true. "Exalted and at home" is a third reading, not either
of the two. A test asserts Mercury/Virgo is the only such overlap, so if a
second one ever appears the precedence comment has stopped being true.

Exposed additively on `/vedic` as `house_rulers` and `house_ruler_summary`;
a contract test asserts the existing payload was not displaced. `moolatrikona`
is not implemented, and `neutral` therefore means only "none of own sign,
exalted or debilitated" rather than a positive claim about strength.

## The year ahead mixes zodiacs on purpose

`src/year_ahead.py` and `/year-ahead` answer the question people actually
ask, which is not "what is my personal year" but "what changes, when". It
composes five cycles that are already running and resolves them onto one
sorted timeline of dated events. The merged timeline is the whole point: a
caller can get the five parts from five existing endpoints, but not the
boundary arithmetic that reconciles them.

The payload contains both zodiacs, deliberately. Profections are a tropical
technique and the Vimshottari dasha is sidereal, and the two are about 24
degrees apart, so reading the Lord of the Year off a sidereal Ascendant
would put roughly one year in three in the wrong sign. Every section names
its own `zodiac` and a test asserts those labels, because the failure here
is silent.

**An unknown birth time does not thin this evenly, and that asymmetry is the
reason the module exists rather than a caller stitching the parts together:**

| layer | without a birth time |
|---|---|
| personal year, month, pinnacles | unaffected, date arithmetic only |
| profected house | unaffected, age arithmetic only |
| profected sign, Lord of the Year | withheld, the Ascendant covers 360 deg in a day |
| dasha | withheld unless every hour of the birth day agrees |
| transiting sign changes | unaffected, the sky on a date is fixed |
| transiting natal houses | withheld, counted from the lagna |

The dasha case is the subtle one. A stable janma nakshatra is **not**
sufficient. The balance remaining at birth also depends on how far into the
nakshatra the Moon had travelled, and that moves every boundary date by up
to the length of a whole mahadasha, which is twenty years for Venus. So the
birth day is sampled hour by hour, in LOCAL clock time rather than UT, and a
period is named only if every sample agrees. On the reference chart the
nakshatra is stable and the dasha is still withheld, which is pinned as a
test so an implementation that checks only the nakshatra fails.

Ingresses are scanned a day at a time at noon UT, which is also the honest
resolution, and a retrograde re-entry is reported as its own ingress because
a planet backing into the previous sign has genuinely returned to that
theme. Timeline text states the fact and never advises; a test bans the
verdict words, since an interpretation baked in here cannot be overridden by
a caller who reads it differently.

## Deliberately not exposed

`src/ashtakoota.py` is complete and tested but has **no endpoint**, and
`api/main.py` does not import it. It derives eight factors from the two
sidereal Moon positions alone, ignores everything else in both charts, and
then reports a confident number out of 36. That is a screening heuristic, not
a reading, and the output is not legible to a reader without a glossary.

`tests/test_api_contract.py` asserts the absence. Do not wire it up without
asking first. If a compatibility score is wanted, build one that reads the
whole chart.

## Ephemeris data

Main planets use Swiss Ephemeris's built-in **Moshier** analytical model. No
planet `.se1` files bundled.

**Chiron and Juno require `data/ephe/seas_18.se1`** (bundled, 223 KB). Moshier
cannot compute asteroids. `EPHE_PATH` env var points at it; the Dockerfile sets
`ENV EPHE_PATH=/app/data/ephe`.

**Numbered asteroids past the big four each need their own data file**, which
`seas_18.se1` does not contain. `./fetch_asteroid_ephe.sh` downloads the seven
used by `src/asteroids.py` into `ephe_ast/`, which is **gitignored**: the data is
Astrodienst's and this repo is public. Files bucket by thousands, so Eros (433)
lands in `ast0/` while Lilith (1181) and Amor (1221) land in `ast1/` — getting
that wrong is what makes a download 404. Without the files those bodies are
reported as `unavailable`; they never silently read as 0 Aries.

Two traps worth knowing, both already fixed and both covered by tests:

- Every function here calls `set_ephe_path`, so that value **must** carry the
  asteroid directory. Setting it to the bundled directory alone silently breaks
  every asteroid lookup made afterwards in the same process.
- `swe.get_ayanamsa_ut` omits a nutation correction that `FLG_SIDEREAL` applies,
  so it disagrees with the positions it supposedly describes by about 8.2
  arcseconds. `vedic.py` reports `get_ayanamsa_ex_ut` instead.

`/health` recomputes the reference chart on every call and reports its arcminute
error, so a bad deploy is loud rather than silently wrong.

## Build notes

- `pyswisseph` has C++ sources, so the image needs **`build-essential`**, not
  just `gcc`
- Do not add `TestClient` to the build gate; it drags in `httpx`. Call the
  endpoint functions directly

## Deploy

Fly.io, region yyz, `auto_stop_machines = "suspend"`, `min_machines_running = 0`.
API key lives in Fly secrets and in Supabase (`ENGINE_API_KEY`) for the portal's
`engine-proxy` edge function.

**Never put the key in a `VITE_` variable.** Vite compiles those into the browser
bundle. See DEPLOY.md.

## Licence

`pyswisseph` is dual-licensed AGPL or commercial. This project takes AGPL, which
is why the source is public: running AGPL software as a network service entitles
users to the source. The **engine repo is public; the platform layer**
(accounts, tiers, interpretation content) **stays private** and calls this API.

`SKYFIELD_EXPERIMENT.md` documents a parked route to a fully permissive stack
(Skyfield + NASA JPL) if that ever needs to change.

## House style, applies to code comments and copy alike

- **No em dashes. Anywhere.** Use a comma, a full stop, or a colon.
- **No Jovian Archive trademarks.** Say Alchemy Wheel and Design Chart. Gate
  names come from `gate_names.py`, which uses the classical I Ching hexagram
  names deliberately, not Jovian keynotes.
- Interpretation copy: describe mechanics, not destiny. No prediction, no
  flattery. Name the difficulty as plainly as the gift.
- No personal birth data in the public repo.
