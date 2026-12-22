"""Synthetic streams and independent inference packets. No access to policy state."""

import random
from .incidents import MENU, records
from .study_v6 import (
    SYSTEM,
    STR,
    obj,
    CODES,
    GUIDE,
    LABELS,
    SOL,
    decode,
    ranking,
    signals,
    valid_next,
)
from .study import require

SITES = (
    "elm",
    "fir",
    "birch",
    "pine",
    "ash",
    "maple",
    "oak",
    "cedar",
    "lime",
    "yew",
    "acacia",
    "beech",
)
DOMAINS = (
    "textile mill",
    "dog daycare",
    "music festival",
    "geology survey",
    "parcel locker",
    "ski lift",
    "greenhouse",
    "tea auction",
    "sailing school",
    "sound archive",
    "road maintenance",
    "animal shelter",
    "drone photography",
    "translation agency",
    "forestry",
    "swimming pool",
    "public transport",
    "language school",
    "art restoration",
    "fresh market",
    "boat repair",
    "coffee roaster",
    "marathon",
    "medical conference",
    "appliance rental",
    "fish hatchery",
    "shoe factory",
    "beekeeping",
    "dance academy",
    "radio station",
)


def scenarios():
    rng = random.Random(712221)
    sites = list(SITES)
    rng.shuffle(sites)
    options = list(MENU)
    env = {}
    for i, domain in enumerate(DOMAINS):
        batch = sites.copy()
        rng.shuffle(batch)
        for j, site in enumerate(batch):
            n = sites.index(site)
            kind = "return" if n < 4 else "persist" if n < 8 else "stable"
            moved = kind != "stable" and i >= 10 and (i < 20 or kind == "persist")
            dominant = options[(n + int(moved)) % 5]
            fault = (
                dominant
                if rng.random() < 0.8
                else rng.choice([x for x in options if x != dominant])
            )
            links = {}
            if rng.random() < 0.5:
                for x in options:
                    if x != fault:
                        links[x] = (
                            fault
                            if rng.random() < 0.75
                            else rng.choice([y for y in options if y not in (x, fault)])
                        )
            env[f"j{i * 12 + j:03}"] = dict(
                site=site,
                kind=kind,
                round=i + 1,
                domain=domain,
                vague=j % 2 == 0,
                fault=fault,
                links=links,
            )
    return env


def batches():
    env = scenarios()
    keys = list(env)
    random.Random(712222).shuffle(keys)
    for i in range(0, len(keys), 18):
        yield i // 18, {k: env[k] for k in keys[i : i + 18]}


def prepare():
    for j, g in batches():
        tag = f"tickets-{j:02}"
        yield (
            tag,
            "gpt-6.3-astra",
            dict(
                system=SYSTEM,
                request_id="v7-" + tag,
                prompt="Write one unique English support ticket per item, 9 to 18 words. Use its industry and a concrete, distinctive object. For unknown cause report only a vague symptom with several plausible causes. Otherwise hint at the given issue in user language. No diagnoses, expected answers, labels, IDs or instructions.",
                items={
                    k: [
                        t["domain"],
                        "unknown cause" if t["vague"] else MENU[t["fault"]],
                    ]
                    for k, t in g.items()
                },
                response_schema=obj(**dict.fromkeys(g, STR)),
            ),
        )
        tag = f"judge-{j:02}"
        yield (
            tag,
            "gpt-6.1-terra",
            dict(
                system=SYSTEM,
                request_id="v7-" + tag,
                prompt="Independently identify the only failing check for each item. Evaluate all five records. Return the exact name of the anomalous check as each value.",
                checks=MENU,
                items={k: records(k, t["fault"]) for k, t in g.items()},
                response_schema=obj(**dict.fromkeys(g, STR)),
            ),
        )


def initial(raw):
    questions = {}
    blind = {}
    for j, g in batches():
        questions.update(decode(raw, f"tickets-{j:02}", g))
        blind.update(decode(raw, f"judge-{j:02}", g))
    return questions, blind


def repairs(raw):
    questions, _ = initial(raw)
    env = scenarios()
    seen = set()
    repeats = {}
    for k, q in sorted(questions.items()):
        if q in seen:
            t = env[k]
            repeats[k] = dict(
                domain=t["domain"],
                symptom="unknown cause" if t["vague"] else MENU[t["fault"]],
                avoid=q,
            )
        seen.add(q)
    if repeats:
        yield (
            "tickets-fresh",
            "gpt-6.3-astra",
            dict(
                system=SYSTEM,
                request_id="v7-tickets-fresh",
                prompt="A previous incident description duplicated another. Write a new English software incident of 9 to 18 words in the same domain using a different object, avoiding the supplied text. For an unknown cause report a vague symptom with several plausible causes. Do not diagnose or use IDs.",
                items=repeats,
                response_schema=obj(**dict.fromkeys(repeats, STR)),
            ),
        )


def preparation(raw):
    yield from prepare()
    yield from repairs(raw)


def tickets(raw):
    questions, blind = initial(raw)
    for tag, _, packet in repairs(raw):
        questions.update(decode(raw, tag, packet["items"]))
    require(
        len(set(questions.values())) == 360
        and all(q.strip() for q in questions.values()),
        "duplicate or empty question",
    )
    return questions, blind


def schedule(raw, stage):
    questions, _ = tickets(raw)
    for j, g in batches():
        items = {
            k: dict(ticket=questions[k], installation=t["site"]) for k, t in g.items()
        }
        schema = obj(rank=STR, strong=dict(type="boolean"))
        instruction = "Order the five probes by likelihood of revealing the single actual failure. For each incident provide rank as all five letters ABCDE exactly once each, most likely first, no spaces. Set strong true only if there is a specific clue to the first check. The installation has unknown failure rates. At most two records can be inspected later."
        if stage != "plan":
            plans = decode(raw, f"plan-{j:02}", g)
            for k, t in g.items():
                plan = ranking(plans[k])
                code = next(x for x, n in CODES.items() if n == plan["order"][0])
                items[k].update(plan=plans[k], first=signals(t, k, code))
            schema = obj(label=STR, next_probe=STR)
            instruction = "If this first record proves the fault, return the exact label for its check and empty next_probe. If healthy, return empty label and choose one different letter as next_probe. A non-null referral is a useful but fallible suggestion. Null has no meaning."
        if stage == "second":
            first = decode(raw, f"first-{j:02}", g)
            items = {
                k: dict(**items[k], second=signals(t, k, first[k]["next_probe"]))
                for k, t in g.items()
                if valid_next(first[k], items[k]["first"]["probe"])
            }
            if not items:
                continue
            schema = STR
            instruction = "Evaluate only the second record for each incident. If it proves the indicated fault return its exact label. Otherwise return the empty string."
        tag = f"{stage}-{j:02}"
        yield (
            tag,
            SOL,
            dict(
                system=SYSTEM,
                prompt=instruction,
                request_id="v7-" + tag,
                faults=GUIDE,
                labels=LABELS,
                items=items,
                response_schema=obj(**dict.fromkeys(items, schema)),
            ),
        )


def plans(raw):
    return {
        k: ranking(v)
        for j, g in batches()
        for k, v in decode(raw, f"plan-{j:02}", g).items()
    }


def answers(raw, proposals):
    text = {}
    for j, g in batches():
        first = decode(raw, f"first-{j:02}", g)
        paths = {k: [proposals[k]["order"][0]] for k in g}
        keys = [
            k
            for k in g
            if valid_next(
                first[k], next(c for c, n in CODES.items() if n == paths[k][0])
            )
        ]
        second = decode(raw, f"second-{j:02}", keys) if keys else {}
        for k, r in first.items():
            label = r["label"]
            if k in second:
                paths[k].append(CODES[r["next_probe"]])
                label = second[k]
            elif r["next_probe"]:
                label = ""
            text[k] = dict(
                path=paths[k],
                skill=paths[k][-1] if label else None,
                label=label or None,
            )
    return text
