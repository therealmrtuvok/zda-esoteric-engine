#!/usr/bin/env python3
"""
Build a dated content bank from the engine.

The point of this file: most content calendars are a list of topics someone
has to write. This one is already written. Every row pulls its substance from
the interpretation tables, so a post is a formatting job rather than a blank
page.

Pillars rotate so the feed does not read as one thing repeated:
  SKY      what the sky is doing on that exact date. Nobody else has this.
  GATE     one of the 64, with its hanging line. The most personal angle.
  CHANNEL  one of the 36, mechanic plus cost.
  NUMBER   personal day, month, year, life path.
  TAROT    one of the 22 cards already live on the site.

Usage:
  python tools/build_content_bank.py --start 2026-11-17 --days 60 \
      --cadence 2 --out content-bank.md
"""
import argparse, json, sys
from datetime import date, timedelta
sys.path.insert(0, ".")

from src.ephemeris_core import julian_day, calc_at_jd
from src.hd_tables import longitude_to_activation
from src.gate_names import GATE_NAMES
from src.hd_meanings import GATE_MEANINGS, CHANNEL_MEANINGS, describe_channel
from src.numerology_meanings import PERSONAL_DAYS, PERSONAL_MONTHS
from src.interpretations import LIFE_PATHS, PERSONAL_YEARS
from src.sky_events import mundane_events

# Tarot copy is read from the live site rather than restated here, so the
# posts always match what a reader lands on.
def load_tarot(site="~/Documents/GitHub/zero-degree-alchemy/tarot"):
    import os, re, html
    root = os.path.expanduser(site)
    cards = []
    for d in sorted(os.listdir(root)):
        page = os.path.join(root, d, "index.html")
        if not os.path.isfile(page):
            continue
        s = open(page).read()
        name = re.search(r"<h1[^>]*>(.*?)</h1>", s, re.S)
        kw = re.search(r'class="subtitle"[^>]*>(.*?)</', s, re.S)
        body = re.search(r"<h2[^>]*>.*?</h2>\s*<p>(.*?)</p>", s, re.S)
        if not (name and body):
            continue
        clean = lambda m: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", m))).strip()
        cards.append(dict(slug=d, name=clean(name.group(1)),
                          kw=clean(kw.group(1)) if kw else "",
                          body=clean(body.group(1))))
    return cards


def sky_line(e):
    if e["kind"] == "station":
        return (f"{e['body'].title()} turns {e['direction']} at "
                f"{e['degree']}° {e['sign']}")
    if e["kind"] == "eclipse":
        kind = "solar" if e["body"] == "sun" else "lunar"
        return f"{e['eclipse_kind'].title()} {kind} eclipse, {e['degree']}° {e['sign']}"
    if e["kind"] == "lunation":
        return f"{e['phase'].title()} moon at {e['degree']}° {e['sign']}"
    if e["kind"] == "ingress":
        b = e["body"].replace("true_node", "North node").title()
        return f"{b} enters {e['sign']}"
    return e["kind"]


def build(start, days, cadence):
    TAROT = load_tarot()
    end = start + timedelta(days=days)
    jd0, jd1 = julian_day(start.year, start.month, start.day, 0), \
               julian_day(end.year, end.month, end.day, 0)
    sky = {}
    for e in mundane_events(jd0, jd1):
        sky.setdefault(e["date"], []).append(e)

    # post days only, at the requested cadence per week
    step = max(1, round(7 / cadence))
    post_days = [start + timedelta(days=i) for i in range(0, days, step)]

    gates = [g for g in range(1, 65)]
    channels = sorted(CHANNEL_MEANINGS)
    posts, gi, ci, ti, ni = [], 0, 0, 0, 0
    nums = ([("Personal day", k, v) for k, v in sorted(PERSONAL_DAYS.items())] +
            [("Personal month", k, v) for k, v in sorted(PERSONAL_MONTHS.items())] +
            [("Life path", k, v[1]) for k, v in sorted(LIFE_PATHS.items())])

    for i, d in enumerate(post_days):
        k = d.isoformat()
        jd = julian_day(d.year, d.month, d.day, 12)
        sg, sl, *_ = longitude_to_activation(calc_at_jd(jd)["sun"]["longitude"])
        todays_sky = sky.get(k, [])

        # a real sky event always wins the slot, it is the timeliest thing available
        if todays_sky:
            e = todays_sky[0]
            posts.append(dict(date=k, pillar="SKY", hook=sky_line(e),
                body=(f"Sun is in gate {sg}.{sl}, {GATE_NAMES[sg]}. "
                      f"{GATE_MEANINGS[sg]['theme']}"),
                cta="What are you noticing today?", link="/decode.html",
                format="Single image or short video"))
            continue

        pillar = ["GATE", "CHANNEL", "NUMBER", "TAROT"][i % 4]
        if pillar == "GATE":
            g = gates[gi % 64]; gi += 1
            posts.append(dict(date=k, pillar="GATE",
                hook=f"Gate {g}: {GATE_NAMES[g]}",
                body=f"{GATE_MEANINGS[g]['theme']}\n\nWhen it hangs: {GATE_MEANINGS[g]['hanging']}",
                cta="Do you have this gate? Run your chart.",
                link="/human-design-chart.html", format="Carousel, 2 slides"))
        elif pillar == "CHANNEL":
            lo, hi = channels[ci % 36]; ci += 1
            c = describe_channel(lo, hi)
            posts.append(dict(date=k, pillar="CHANNEL",
                hook=f"Channel {lo}-{hi}: {c['name']}",
                body=f"{c['mechanic']}\n\nThe cost: {c['difficulty']}",
                cta="Check whether this one runs in you.",
                link="/human-design-chart.html", format="Carousel, 3 slides"))
        elif pillar == "NUMBER":
            label, num, text = nums[ni % len(nums)]; ni += 1
            posts.append(dict(date=k, pillar="NUMBER",
                hook=f"{label} {num}", body=text,
                cta="Work out yours in about ten seconds.",
                link="/life-path-number-calculator.html", format="Single image"))
        else:
            c = TAROT[ti % len(TAROT)]; ti += 1
            hook = f"{c['name']}" + (f" · {c['kw']}" if c["kw"] else "")
            posts.append(dict(date=k, pillar="TAROT", hook=hook,
                body=c["body"],
                cta="Full symbolism and the numerology under it is on the site.",
                link=f"/tarot/{c['slug']}/", format="Card image plus text"))
    return posts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", required=True)
    ap.add_argument("--days", type=int, default=60)
    ap.add_argument("--cadence", type=int, default=2, help="posts per week")
    ap.add_argument("--out", default="content-bank.md")
    a = ap.parse_args()
    posts = build(date.fromisoformat(a.start), a.days, a.cadence)

    from collections import Counter
    mix = Counter(p["pillar"] for p in posts)
    lines = [f"# Content bank", "",
             f"{len(posts)} posts covering {a.days} days from {a.start}, "
             f"at {a.cadence} a week.", "",
             "Mix: " + ", ".join(f"{k} {v}" for k, v in mix.most_common()), "",
             "Every body below is already written. This is a formatting job, "
             "not a writing job.", "", "---", ""]
    for p in posts:
        lines += [f"## {p['date']}  ·  {p['pillar']}", "",
                  f"**{p['hook']}**", "", p["body"], "",
                  f"CTA: {p['cta']}  ", f"Link: `{p['link']}`  ",
                  f"Format: {p['format']}", "", "---", ""]
    open(a.out, "w").write("\n".join(lines))
    print(f"{len(posts)} posts -> {a.out}")
    for k, v in mix.most_common():
        print(f"   {k:<8} {v}")


if __name__ == "__main__":
    main()
