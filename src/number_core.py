"""
One source of truth for what each number means, before any context is applied.

Every numerology cycle in this engine lands on the same small set of numbers.
A 6 is a 6 whether it arrives as a life path, a pinnacle, a challenge or a
personal day. What changes is not the theme but the *vector*: which pole of the
number the context points at, and over what span.

Before this module, LIFE_PATHS, PERSONAL_YEARS, PERSONAL_MONTHS and
PERSONAL_DAYS each described the character of every number from scratch. Five
descriptions of a 6 with no single source of truth, free to drift apart. This
holds the invariant once and lets each context add only what is genuinely its
own.

The vectors:

    life_path   the assignment, lifelong
    pinnacle    the climate of a chapter, nine years or more
    challenge   the distortion: the shadow pole, recurring
    cycle       the weather: personal year, month, day

That is why challenge 6 reads as intolerance while life path 6 reads as the
nurturer. One essence, opposite vectors. A challenge is not a separate topic,
it is the number malfunctioning, so CHALLENGE_WORK carries only what has to be
built and the shadow comes from the core.

Titles match interpretations.LIFE_PATHS so the two can never contradict. 0 is
the exception: it has no life path and appears only as a challenge.

DRAFT COPY, same standing as interpretations.py. Written to be edited into the
practitioner's own voice. Every string is a plain dict entry.

Voice rules, inherited from interpretations.py:
  - address the reader as "you"
  - describe mechanics, not destiny
  - name the difficulty as plainly as the gift
  - short sentences; no exclamation marks; no emoji
"""

# ---------------------------------------------------------------------------
# Which numbers can actually occur, per context.
#
# These are arithmetic facts about the systems, not conventions, and each is
# asserted by validate() and by the test suite:
#
#   * A challenge is |a - b| where a and b are single digits 1 to 9, so it
#     lands in 0 to 8 and is never a master number. An 11 challenge means
#     pinnacles._parts() leaked a master into the inputs.
#   * A pinnacle can be 1 to 9, 11 or 22, never 33. The largest possible
#     pinnacle sum is 11 + 11 = 22, reached only by the third pinnacle, since
#     P3 = P1 + P2 and the others are sums of two single digits.
#   * 33 occurs as a life path but never as a pinnacle or a challenge.
# ---------------------------------------------------------------------------
CHALLENGE_VALUES = frozenset(range(0, 9))
PINNACLE_VALUES = frozenset({1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 22})
LIFE_PATH_VALUES = frozenset({1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 22, 33})
CYCLE_VALUES = frozenset({1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 22, 33})

# A 22 pinnacle is structurally restricted to the third position. Stated here
# so an interpretation layer can say so rather than imply it is possible at any
# age. See validate() and test_number_core.py.
PINNACLE_22_ONLY_INDEX = 3


# ---------------------------------------------------------------------------
# The invariant. Title, essence, and both poles.
#
# essence: what the number is about, with no context and no advice.
# gift:    the number working. What a reader gets when it goes well.
# shadow:  the number distorted. This is also the content of its challenge.
# ---------------------------------------------------------------------------
NUMBER_CORE: dict[int, dict[str, str]] = {
    0: {
        "title": "The Open Field",
        "essence": "Unformed potential. No fixed charge, and nothing pushing "
                   "back at you.",
        "gift": "No besetting weakness to work around. You are free to go in "
                "any direction, and genuinely able to.",
        "shadow": "Nothing defines the direction either. Without an obstacle "
                  "to push against, you drift until you choose one on purpose.",
    },
    1: {
        "title": "The Initiator",
        "essence": "The self as origin. One thing, standing alone, going first.",
        "gift": "You decide, you start, and you can carry something by "
                "yourself when there is nobody else to carry it.",
        "shadow": "You isolate, or you dominate to prove you can stand alone. "
                  "Both are the same refusal to need anyone.",
    },
    2: {
        "title": "The Diplomat",
        "essence": "The pair. Two things in relation, and everything that "
                   "happens in the gap between them.",
        "gift": "You read people accurately and your timing is good. You can "
                "hold a relationship through things that would break it.",
        "shadow": "You defer. You absorb what other people feel and submerge "
                  "your own position to keep the peace, then wait to be told "
                  "it was allowed.",
    },
    3: {
        "title": "The Communicator",
        "essence": "Expression and imagination. The inner thing made outer, "
                   "through voice, image or form.",
        "gift": "You get it out. What other people carry around unsaid, you "
                "can put into words or work that lands, and you can see the "
                "version of a thing that does not exist yet.",
        "shadow": "You scatter across five things, or you charm around the "
                  "subject instead of saying it. Everything expressed except "
                  "the thing.",
    },
    4: {
        "title": "The Builder",
        "essence": "Form. Matter, structure, and the slow work that makes a "
                   "thing hold. Growth that comes through order rather than "
                   "in spite of it.",
        "gift": "You build what lasts. You will do the unglamorous middle that "
                "most people skip, which is why your work stands up.",
        "shadow": "Rigidity, or hiding inside the detail because the detail is "
                  "safer than the risk. The structure becomes the point.",
    },
    5: {
        "title": "The Seeker",
        "essence": "Motion. Change, the body, the senses, experience gathered "
                   "by moving through it.",
        "gift": "You adapt fast and you are alive to what is in front of you. "
                "Change does not frighten you, which makes you useful when it "
                "arrives.",
        "shadow": "You leave before anything finishes and call it freedom. "
                  "Held tightly enough, the freedom becomes its own cage.",
    },
    6: {
        "title": "The Nurturer",
        "essence": "Care, and the standard it is held to. Responsibility for "
                   "what is yours, a sense of what is fair inside it, and the "
                   "instinct to protect it.",
        "gift": "You carry people. You make a place that other people can "
                "live in, you know what is fair, and you will defend it.",
        "shadow": "Standards nobody can meet, including you. You refuse the "
                  "imperfect version rather than accept it, the care turns "
                  "into control, and the sense of fairness goes rigid.",
    },
    7: {
        "title": "The Mystic",
        "essence": "Interiority. Analysis, awareness, and the turn inward "
                   "toward what cannot be gathered by moving.",
        "gift": "Depth and discrimination. You can take a thing apart and you "
                "can sit with it until it opens, which is two capacities most "
                "people have neither of.",
        "shadow": "You withdraw to think and then stay withdrawn. The thinking "
                  "becomes the hiding place, and nothing comes back out.",
    },
    8: {
        "title": "The Steward",
        "essence": "Power in matter, earned through experience. Force, "
                   "consequence, resources, and the material result of what "
                   "you set in motion.",
        "gift": "You handle authority and money without flinching, and you "
                "can make a thing land in the real world.",
        "shadow": "You hoard it or you refuse to touch it. Both come from the "
                  "same discomfort with wanting it out loud.",
    },
    9: {
        "title": "The Old Soul",
        "essence": "Completion, and the giving away that completes it. The "
                   "circuit closing, and the harvest handed out rather than "
                   "kept. Both poles are the 9, and a reading that uses only "
                   "the ending half has the number half wrong.",
        "gift": "You see the whole arc and you release cleanly. What you "
                "learned goes back out to other people instead of staying "
                "with you, which is where the generosity and the forgiveness "
                "come from.",
        "shadow": "You hold on past the end, or you let go of everything at "
                  "once to avoid grieving one thing. The giving outward can "
                  "also become the hiding place: easier to pour into everyone "
                  "else than to finish your own ending.",
    },
    11: {
        "title": "The Illuminator",
        "essence": "The 2 with the insulation stripped off. Pure relation, "
                   "pure reception, no filter.",
        "gift": "You pick up what other people cannot register, and you can "
                "transmit it. The sensitivity is the instrument, not a fault.",
        "shadow": "Nervous system overload and no boundary. You mistake "
                  "everyone else's feeling for your own and cannot find where "
                  "you end.",
    },
    22: {
        "title": "The Master Builder",
        "essence": "The 4 at scale. Form built to outlast the builder.",
        "gift": "You can hold a long horizon and build something structural "
                "that keeps working after you stop touching it.",
        "shadow": "The scale paralyses the start. Nothing begins because "
                  "nothing available to you is big enough to be worth it.",
    },
    33: {
        "title": "The Teacher",
        "essence": "The 6 turned outward. Care extended past the household to "
                   "the whole.",
        "gift": "Care at scale, and service that actually reaches people "
                "rather than circling your own doorstep.",
        "shadow": "You spend yourself on people who did not ask, and lose "
                  "yourself somewhere inside the giving.",
    },
}


# ---------------------------------------------------------------------------
# The vectors. What each context does to the core.
# ---------------------------------------------------------------------------
CONTEXTS: dict[str, dict[str, str]] = {
    "life_path": {
        "label": "Life Path",
        "span": "the whole life",
        "frame": "This is the assignment. It does not change and you do not "
                 "finish it, you get better at it.",
        "pole": "both",
        "values": LIFE_PATH_VALUES,
    },
    "pinnacle": {
        "label": "Pinnacle",
        "span": "a chapter of nine years or more",
        "frame": "This is the climate of the chapter, not a task you chose. "
                 "It sets what the years are about whether or not you agree.",
        "pole": "both",
        "values": PINNACLE_VALUES,
    },
    "challenge": {
        "label": "Challenge",
        "span": "recurring, underneath the chapter",
        "frame": "This is the number malfunctioning, and it keeps presenting "
                 "until it is learned. Read the shadow, not the gift.",
        "pole": "shadow",
        "values": CHALLENGE_VALUES,
    },
    "cycle": {
        "label": "Cycle",
        "span": "a year, a month or a day",
        "frame": "This is weather. It passes, and pushing against it costs "
                 "more than working with it.",
        "pole": "both",
        "values": CYCLE_VALUES,
    },
}


# ---------------------------------------------------------------------------
# Challenge: the one thing the context adds that the core cannot.
#
# The shadow is already in NUMBER_CORE. What a challenge needs on top is the
# direction of travel: the capacity you have to build, which is the opposite
# of the shadow rather than a restatement of it.
# ---------------------------------------------------------------------------
CHALLENGE_WORK: dict[int, str] = {
    0: "Choose a direction without an obstacle to define it. Nothing will "
       "force your hand, so the choosing has to be deliberate.",
    1: "Decide and lead without needing anyone to ratify it, and without "
       "flattening the people around you to feel certain.",
    2: "Act on your own read instead of waiting to be told it is allowed. The "
       "sensitivity stays; the deferring goes.",
    3: "Put the real content into words rather than circling it, and finish "
       "one thing instead of starting five.",
    4: "Build without the building becoming your whole personality. Structure "
       "is the means, not the shelter.",
    5: "Stay long enough for something to finish. A commitment is not a "
       "confinement, and leaving is not the same as being free.",
    6: "Accept the thing at seventy percent rather than refuse it at less "
       "than a hundred. That includes accepting yourself that way.",
    7: "Come back with what you found instead of keeping it, and let someone "
       "in before you have it solved.",
    8: "Handle authority without hoarding it or giving it away, and be willing "
       "to want material things out loud.",
}


# ---------------------------------------------------------------------------
# Challenge frequency.
#
# Challenges are NOT uniformly distributed, because a challenge is the absolute
# difference of two single digits and small differences have far more ways to
# occur than large ones. Measured over every birth date from 1940 to 2025, all
# four positions pooled. A challenge of 1 is roughly ten times more common than
# a challenge of 8, so a high value is a much stronger signal than a low one
# and an interpretation layer should weight it accordingly.
# ---------------------------------------------------------------------------
CHALLENGE_FREQUENCY: dict[int, float] = {
    0: 12.16, 1: 21.16, 2: 17.51, 3: 14.22, 4: 11.75,
    5: 9.29, 6: 7.19, 7: 4.52, 8: 2.19,
}

# Pinnacles are close to flat, around 11% each, with two exceptions worth
# saying out loud. The 11 absorbs nearly the whole 2 population, because any
# sum totalling 11 stays an 11 rather than reducing to 2. So a 2 pinnacle is
# rare and an 11 pinnacle is not.
PINNACLE_FREQUENCY: dict[int, float] = {
    1: 11.05, 2: 2.15, 3: 11.19, 4: 10.85, 5: 11.15, 6: 11.05,
    7: 11.15, 8: 11.04, 9: 11.12, 11: 9.00, 22: 0.25,
}


class UnknownNumber(KeyError):
    """A number that cannot occur in the requested context."""


def compose(number: int, context: str) -> dict:
    """
    The core of a number plus what the given context does to it.

    Raises rather than returning a plausible default. A silent wrong answer is
    the failure mode this engine has already been bitten by once: a missing
    master number in PERSONAL_YEARS produced an empty interpretation that read
    as "no meaning today" instead of an error.
    """
    if context not in CONTEXTS:
        raise UnknownNumber(
            f"unknown context {context!r}; expected one of "
            f"{sorted(CONTEXTS)}")
    ctx = CONTEXTS[context]
    if number not in ctx["values"]:
        raise UnknownNumber(
            f"{number} cannot occur as a {ctx['label'].lower()}; "
            f"valid values are {sorted(ctx['values'])}")

    core = NUMBER_CORE[number]
    out = {
        "number": number,
        "context": context,
        "context_label": ctx["label"],
        "span": ctx["span"],
        "frame": ctx["frame"],
        "title": core["title"],
        "essence": core["essence"],
    }
    if ctx["pole"] == "shadow":
        out["reads_as"] = core["shadow"]
        out["work"] = CHALLENGE_WORK[number]
    else:
        out["gift"] = core["gift"]
        out["shadow"] = core["shadow"]
    if context == "challenge":
        out["frequency_pct"] = CHALLENGE_FREQUENCY[number]
    elif context == "pinnacle":
        out["frequency_pct"] = PINNACLE_FREQUENCY[number]
    return out


def validate() -> list[str]:
    """
    Prove coverage by enumeration rather than by assertion.

    Returns a list of problems; an empty list means the tables are complete and
    mutually consistent.
    """
    problems: list[str] = []

    for ctx_name, ctx in CONTEXTS.items():
        for n in sorted(ctx["values"]):
            if n not in NUMBER_CORE:
                problems.append(
                    f"{ctx_name}: {n} is a valid value but has no NUMBER_CORE entry")
                continue
            for field in ("title", "essence", "gift", "shadow"):
                if not NUMBER_CORE[n].get(field, "").strip():
                    problems.append(f"NUMBER_CORE[{n}] has empty {field}")

    for n in sorted(CHALLENGE_VALUES):
        if n not in CHALLENGE_WORK or not CHALLENGE_WORK[n].strip():
            problems.append(f"CHALLENGE_WORK missing {n}")
        if n not in CHALLENGE_FREQUENCY:
            problems.append(f"CHALLENGE_FREQUENCY missing {n}")
    for n in sorted(PINNACLE_VALUES):
        if n not in PINNACLE_FREQUENCY:
            problems.append(f"PINNACLE_FREQUENCY missing {n}")

    extra = set(CHALLENGE_WORK) - CHALLENGE_VALUES
    if extra:
        problems.append(
            f"CHALLENGE_WORK has entries for impossible values {sorted(extra)}")

    # Arithmetic facts, asserted so a future edit cannot quietly break them.
    if 33 in PINNACLE_VALUES:
        problems.append("33 cannot occur as a pinnacle; max sum is 11 + 11")
    if PINNACLE_VALUES & {0}:
        problems.append("0 cannot occur as a pinnacle")
    if CHALLENGE_VALUES & {11, 22, 33}:
        problems.append("challenges are never master numbers")

    for ctx_name, ctx in CONTEXTS.items():
        if ctx["pole"] not in ("both", "shadow"):
            problems.append(f"{ctx_name}: unknown pole {ctx['pole']!r}")
        for field in ("label", "span", "frame"):
            if not str(ctx.get(field, "")).strip():
                problems.append(f"CONTEXTS[{ctx_name}] has empty {field}")

    return problems
