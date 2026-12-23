"""Public solver packets. No gold label or continuation outcome is sent."""

from .stream_v8 import batches
from .study_v6 import (
    SYSTEM,
    STR,
    obj,
    decode,
    CODES,
    GUIDE,
    LABELS,
    SOL,
    ranking,
    valid_next,
)
from .incidents import records
from .study import require

LETTER = {v: k for k, v in CODES.items()}


def job(tag, prompt, items, schema):
    return (
        tag,
        SOL,
        dict(
            system=SYSTEM,
            request_id="v8-" + tag,
            prompt=prompt,
            items=items,
            faults=GUIDE,
            labels=LABELS,
            response_schema=obj(**dict.fromkeys(items, schema)),
        ),
    )


def plan_jobs(questions):
    for i, g in batches():
        items = {
            k: dict(ticket=questions[k]["ticket"], installation=t["site"])
            for k, t in g.items()
        }
        yield job(
            f"plan-{i:02}",
            "Rank the five diagnostic probes in order of likelihood given this ticket. Return rank as five letters ABCDE exactly once each, no spaces, best first. Set strong true only if there is specific evidence for that first choice. At most two reads are available.",
            items,
            obj(rank=STR, strong=dict(type="boolean")),
        )


def permutation(item):
    """Stable completion of duplicate letters, identical in every arm."""
    letters = item["rank"].replace(" ", "")
    require(len(letters) == len(CODES) and set(letters) <= set(CODES), "bad alphabet")
    return ranking(dict(item, rank="".join(dict.fromkeys([*letters, *CODES]))))


def proposals(raw):
    return {
        k: permutation(item)
        for i, g in batches()
        for k, item in decode(raw, f"plan-{i:02}", g).items()
    }


def text_jobs(raw, questions, plans, second=False):
    for i, g in batches():
        items = {}
        first = decode(raw, f"inspect-{i:02}", g) if second else {}
        for k, t in g.items():
            n = plans[k]["order"][0]
            if second:
                if not valid_next(first[k], LETTER[n]):
                    continue
                n = CODES[first[k]["next_probe"]]
            items[k] = dict(
                ticket=questions[k]["ticket"],
                check=LETTER[n],
                record=records(k, t["fault"])[n],
                note=questions[k]["note"],
            )
        if not items:
            continue
        if second:
            yield job(
                f"second-{i:02}",
                "Return the exact label for this last check only if its record proves the failure, otherwise an empty string. The note alone cannot prove a failure.",
                items,
                STR,
            )
        else:
            yield job(
                f"inspect-{i:02}",
                "Return the exact fault label if proven by this record, with empty next_probe. Otherwise return empty label and choose one different probe letter with help from the new technician note.",
                items,
                obj(label=STR, next_probe=STR),
            )


def text_rows(raw, plans):
    for i, g in batches():
        first = decode(raw, f"inspect-{i:02}", g)
        paths = {k: plans[k]["order"][:1] for k in g}
        keys = [k for k in g if valid_next(first[k], LETTER[paths[k][0]])]
        second = decode(raw, f"second-{i:02}", keys) if keys else {}
        for k, r in first.items():
            label = r["label"]
            if k in second:
                paths[k].append(CODES[r["next_probe"]])
                label = second[k]
            elif r["next_probe"]:
                label = ""
            yield (
                k,
                dict(
                    path=paths[k],
                    skill=paths[k][-1] if label else None,
                    label=label or None,
                ),
            )


def retry_job(tag, mode, requests, questions):
    items = {}
    for k, r in sorted(requests.items()):
        card = dict(
            ticket=r["question"],
            prior="".join(LETTER[n] for n in r["previous"]),
            allowed="".join(LETTER[n] for n in r["remaining"]),
        )
        if mode != "blind":
            card["technician_note"] = questions[k]["note"]
        if mode in ("feedback", "online"):
            card.update(
                feedback=r["feedback"],
                observed=[
                    dict(check=LETTER[s["skill"]], label=s["label"])
                    for s in r["checked"]
                ],
            )
        items[k] = card
    request = job(
        tag,
        "Choose one next diagnostic probe from allowed letters in each item. Rethink the previous ranking using only available evidence. Return exactly one uppercase letter per item.",
        items,
        STR,
    )
    request[2]["response_schema"] = obj(
        **{k: dict(type="string", enum=list(c["allowed"])) for k, c in items.items()}
    )
    return request


def revised(raw, tag, packets):
    answers = decode(raw, tag, packets)
    for k, v in answers.items():
        require(isinstance(v, str), "malformed revision")
    return {k: CODES.get(v.strip()) for k, v in answers.items()}


def reports(online, exchange):
    """Report observed status only. The model never feeds back into the action."""
    from . import v8

    groups = list(batches())

    def packet(tag, items):
        return (
            tag,
            SOL,
            dict(
                system=SYSTEM,
                request_id="v8-" + tag,
                prompt="Report the exact checked status of each operation. Copy its status field only. Do not infer success from a diagnosis.",
                items=items,
                response_schema=obj(**dict.fromkeys(items, STR)),
            ),
        )

    pending = []
    for i, g in groups:
        items = {
            k: dict(
                status=online[k]["status"],
                reason=online[k]["reason"],
                finding=online[k]["label"],
            )
            for k in g
        }
        pending.append(packet(f"report-{i:02}", items))
    raw = exchange(pending)
    first = {}
    retry = []
    output = {}
    for tag, _, p in pending:
        items = p["items"]
        first.update(decode(raw, tag, items))
        errors = {
            k: dict(
                v,
                previous=first[k],
                feedback="Label disagrees with checked status. Read the status again.",
            )
            for k, v in items.items()
            if first[k] != v["status"]
        }
        if errors:
            retry.append(packet("repair-" + tag, errors))
    second = {}
    if retry:
        raw = exchange(retry)
        for tag, _, p in retry:
            second.update(decode(raw, tag, p["items"]))
    for k, r in online.items():
        labels = iter([first[k], second.get(k)])
        output[k] = v8.report(
            dict(status=r["status"], reason=r["reason"], finding=r["label"]),
            lambda _: next(labels),
        )
    return output
