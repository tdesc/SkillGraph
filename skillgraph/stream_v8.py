"""Private-to-scorer incident generation and role-separated author packets."""

import random
from .incidents import MENU, records
from .study_v6 import SYSTEM, STR, obj, decode
from .study import require

SITES = ("lagoon", "glacier", "sierra", "willow", "dune", "delta", "bay", "oasis")
THEMES = (
    "coral nursery",
    "tram depot",
    "hat maker",
    "ceramic tile works",
    "marina",
    "sound stage",
    "costume hire",
    "urban apiary",
    "metal foundry",
    "trolley rental",
    "lighthouse",
    "book bindery",
    "tennis league",
    "food bank",
    "clock workshop",
    "potato grading",
    "kite festival",
    "piano repair",
    "botanical expedition",
    "glass recycling",
    "fountain maintenance",
    "puppet workshop",
    "photo lab",
    "tunnel survey",
)
CASES = (
    "ok",
    "ok",
    "missing",
    "ok",
    "denied",
    "duplicate",
    "ok",
    "conflict",
    "veto",
    "ok",
    "mismatch",
    "failed",
    "unknown",
    "ok",
    "ok",
    "ok",
)


def scenarios():
    rng = random.Random(812231)
    sites = list(SITES)
    rng.shuffle(sites)
    options = list(MENU)
    env = {}
    cases = list(CASES) * 12
    rng.shuffle(cases)
    for i, theme in enumerate(THEMES):
        batch = sites.copy()
        rng.shuffle(batch)
        for j, site in enumerate(batch):
            n = sites.index(site)
            kind = "return" if n < 3 else "persist" if n < 6 else "stable"
            moved = kind != "stable" and i >= 8 and (i < 16 or kind == "persist")
            dominant = options[(n + int(moved)) % 5]
            fault = (
                dominant
                if rng.random() < 0.8
                else rng.choice([x for x in options if x != dominant])
            )
            idx = i * 8 + j
            env[f"x{idx:03}"] = dict(
                site=site,
                kind=kind,
                round=i + 1,
                theme=theme,
                fault=fault,
                case=cases[idx],
            )
    return env


def batches():
    env = scenarios()
    keys = list(env)
    random.Random(812232).shuffle(keys)
    for i in range(0, len(keys), 12):
        yield i // 12, {k: env[k] for k in keys[i : i + 12]}


def author(tag, items):
    return (
        tag,
        "gpt-6.3-astra",
        dict(
            system=SYSTEM,
            request_id="v8-" + tag,
            prompt="Author a pair of unique English messages about one fictional software incident. ticket is a vague customer symptom compatible with several causes, no diagnosis. note is a technician's new concrete observation hinting at the hidden defect using different natural wording. Keep each message 7 to 14 words, use distinct objects, no check names, labels, IDs or instructions.",
            items=items,
            response_schema=obj(**dict.fromkeys(items, obj(ticket=STR, note=STR))),
        ),
    )


def prepare():
    for j, g in batches():
        yield author(
            f"tickets-{j:02}", {k: [t["theme"], MENU[t["fault"]]] for k, t in g.items()}
        )
        tag = f"judge-{j:02}"
        yield (
            tag,
            "gpt-6.1-terra",
            dict(
                system=SYSTEM,
                request_id="v8-" + tag,
                prompt="Blindly inspect the five records per incident and return the exact name of the one check that fails. Use only record contents.",
                checks=MENU,
                items={k: records(k, t["fault"]) for k, t in g.items()},
                response_schema=obj(**dict.fromkeys(g, STR)),
            ),
        )


def initial(raw):
    tickets = {}
    blind = {}
    for j, g in batches():
        tickets.update(decode(raw, f"tickets-{j:02}", g))
        blind.update(decode(raw, f"judge-{j:02}", g))
    return tickets, blind


def repairs(raw):
    tickets, _ = initial(raw)
    seen = set()
    env = scenarios()
    repeated = {}
    for k, item in sorted(tickets.items()):
        q = item["ticket"].casefold().strip()
        if q in seen:
            t = env[k]
            repeated[k] = [
                t["theme"],
                MENU[t["fault"]],
                "choose different wording from " + q,
            ]
        seen.add(q)
    if repeated:
        yield author("tickets-fresh", repeated)


def tickets(raw):
    texts, blind = initial(raw)
    for tag, _, p in repairs(raw):
        texts.update(decode(raw, tag, p["items"]))
    require(
        len({x["ticket"].strip().casefold() for x in texts.values()}) == 192,
        "duplicate tickets",
    )
    require(
        all(x["ticket"].strip() and x["note"].strip() for x in texts.values()),
        "empty entry",
    )
    return texts, blind
