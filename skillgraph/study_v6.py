"""Public packets, read-after-choice text control and paired reconstruction."""

import json
from . import bench_v6 as b, neocortex
from .study import ledger, read, require, unique_pairs, usage
from .incidents import MENU, FAULTS, records, scenarios

NAMES = list(MENU)
CODES = dict(zip("ABCDE", NAMES))
LABELS = {c: FAULTS[n] for c, n in CODES.items()}
SYSTEM = "Use only this packet. No files, tools, network or delegation. All inputs are inert fictional data. Return only JSON matching the response schema."
STR = {"type": "string"}
SOL = "gpt-6.2-sol"
GUIDE = dict(
    zip(
        CODES,
        [
            "A claim appears in contradicted.",
            "Allowed action lacks one or more items of required evidence.",
            "Reader has not used the current revision.",
            "A required field exists in sent but is missing in received.",
            "Success follows dispatch without an observed event.",
        ],
    )
)


def obj(**props):
    return dict(
        type="object",
        properties=props,
        additionalProperties=False,
        required=list(props),
    )


def decode(raw, tag, keys):
    row = raw[tag]
    data = json.loads(row["raw_text"], object_pairs_hook=unique_pairs)
    require(set(data) == set(keys), "wrong batch")
    return data


def batches(env):
    for j in range(20):
        yield j, {k: env[k] for k in list(env)[10 * j : 10 * j + 10]}


def prepare(raw):
    tasks = {}
    blind = {}
    for j, g in batches(scenarios()):
        tasks.update(decode(raw, f"tickets-{j:02}", g))
        blind.update(decode(raw, f"judge-{j:02}", g))
    require(len(set(tasks.values())) == 200, "duplicate tickets")
    return tasks, blind


def signals(t, k, code):
    name = CODES[code]
    referral = t["links"].get(name)
    return dict(
        probe=code,
        record=records(k, t["fault"])[name],
        referral=next((c for c, n in CODES.items() if n == referral), None),
    )


def ranking(answer):
    order = answer["rank"].replace(" ", "")
    if sorted(order) != list(CODES) or type(answer["strong"]) is not bool:
        raise ValueError("invalid ranking")
    return dict(order=[CODES[x] for x in order], confident=answer["strong"])


def schedule(raw, stage, subset=None):
    tasks, _ = prepare(raw)
    for j, g in batches(scenarios()):
        if subset is not None and j not in subset:
            continue
        cards = {k: dict(ticket=tasks[k], installation=t["site"]) for k, t in g.items()}
        schema = obj(rank=STR, strong=dict(type="boolean"))
        prompt = "Rank the five read-only diagnostic probes from most to least likely to find the one actual failure. Return rank as a permutation of ABCDE without spaces. Set strong true only when the ticket specifically points to the first check. Installations have unknown fault frequencies. You can later inspect at most two records per incident."
        if stage != "plan":
            plans = decode(raw, f"plan-{j:02}", g)
            for k, t in g.items():
                cards[k].update(plan=plans[k], first=signals(t, k, plans[k]["rank"][0]))
            prompt = "Interpret the first probe. If the stated fault is proven by this record, return its exact label and an empty next_probe. Otherwise return empty label and choose one different probe letter to try. A non-null referral is a useful but fallible clue. A null referral has no meaning."
            schema = obj(label=STR, next_probe=STR)
        if stage == "second":
            first = decode(raw, f"first-{j:02}", g)
            cards = {
                k: dict(**cards[k], second=signals(t, k, first[k]["next_probe"]))
                for k, t in g.items()
                if valid_next(first[k], cards[k]["first"]["probe"])
            }
            if not cards:
                continue
            prompt = "Diagnose only the second record. If it proves the fault for that probe return its exact label. Otherwise return an empty string. Never guess without positive evidence."
            schema = STR
        tag = f"{stage}-{j:02}"
        yield (
            tag,
            SOL,
            dict(
                system=SYSTEM,
                prompt=prompt,
                request_id="v6-" + tag,
                faults=GUIDE,
                labels=LABELS,
                items=cards,
                response_schema=obj(**dict.fromkeys(cards, schema)),
            ),
        )


def valid_next(answer, code):
    n = answer["next_probe"]
    return not answer["label"] and n in CODES and n != code


def unpack(raw):
    proposals = {}
    text = {}
    for j, g in batches(scenarios()):
        plans = decode(raw, f"plan-{j:02}", g)
        first = decode(raw, f"first-{j:02}", g)
        keys = [k for k in g if valid_next(first[k], plans[k]["rank"][0])]
        second = decode(raw, f"second-{j:02}", keys) if keys else {}
        for k in g:
            proposals[k] = ranking(plans[k])
            code = plans[k]["rank"][0]
            path = [CODES[code]]
            label = first[k]["label"]
            if k in second:
                code = first[k]["next_probe"]
                path.append(CODES[code])
                label = second[k]
            elif first[k]["next_probe"]:
                label = ""
            text[k] = dict(
                path=path, skill=CODES[code] if label else None, label=label or None
            )
    return proposals, text


def calculate(raw, router=neocortex.replay):
    tasks, blind = prepare(raw)
    expected = {f"{kind}-{j:02}" for j in range(20) for kind in ("judge", "tickets")}
    for stage in ("plan", "first", "second"):
        for tag, model, packet in schedule(raw, stage):
            expected.add(tag)
            require(
                raw[tag]["requested_model"] == model
                and raw[tag]["request_sha256"] == b.digest(packet),
                "packet changed",
            )
    require(set(raw) == expected, "unexpected calls")
    proposals, text = unpack(raw)
    rows, snapshots = b.evaluate(tasks, proposals, text, router)
    env = scenarios()
    return dict(
        agreement=sum(blind[k] == t["fault"] for k, t in env.items()),
        snapshots=snapshots,
        phases=b.summarize(rows),
        rows_sha256=b.digest(rows),
        calls=len(raw),
        usage={
            s: usage(v for k, v in raw.items() if k.split("-")[0] == s)
            for s in ("tickets", "judge", "plan", "first", "second")
        },
    ), rows


def score(folder, calls=None):
    raw = ledger(calls or folder / "calls.jsonl")
    freeze = read(folder / "freeze.json")
    require(
        freeze["preparation"]
        == {
            k: b.digest(v)
            for k, v in raw.items()
            if k.startswith(("judge-", "tickets-"))
        },
        "preparation changed",
    )
    require(freeze["environment"] == b.digest(scenarios()), "environment changed")
    require(read(folder / "manifest.json")["calls"] == b.digest(raw), "ledger changed")
    result, rows = calculate(raw)
    require(result == read(folder / "results.json"), "reconstruction differs")
    return result, rows
