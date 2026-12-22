"""Recount SkillBench evidence and optionally reconstruct both versions' prompts offline."""

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

from skillgraph.bench_v4 import usage
from skillgraph.study import ledger, read, require, unique_pairs

HERE = Path(__file__).parent
PLAN = read(HERE / "plan.json")
MODELS = PLAN["profiles"]
IDS = [f"q{j}{i}" for j in range(4) for i in range(8)]


def jobs():
    for a in PLAN["arms"]:
        for k in range(1 if a == "G" else len(MODELS)):
            for j in range(4):
                yield a, k, j


def answer(row):
    return json.loads(row["raw_text"], object_pairs_hook=unique_pairs)


def digest(request):
    raw = json.dumps(request, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return sha256(raw.encode()).hexdigest()


def validate_sources(tasks, key, blind, prep, calls):
    for name, value in read(HERE / "freeze.json").items():
        require(sha256((HERE / name).read_bytes()).hexdigest() == value, name)
    require(set(tasks) == set(key) == set(blind) == set(IDS), "item grid")
    require(
        len({json.dumps(t["data"], sort_keys=True) for t in tasks.values()}) == 32,
        "duplicate record",
    )
    requests = read(HERE / "authoring.json")
    require(set(requests) == set(prep), "preparation calls")
    for tag, row in prep.items():
        require(digest(requests[tag]) == row["request_sha256"], "author prompt")
    require(
        max(x["ended_ns"] for x in prep.values())
        < min(x["started_ns"] for x in calls.values()),
        "preparation order",
    )
    for i, t in tasks.items():
        author = prep["extra" if i == "q25" else "author" + i[1]]
        check = prep["check" + i[1]]
        require(author["requested_model"] != check["requested_model"], "same profile")
        require(requests["check" + i[1]]["items"][i] == t, "blind input")
        a, b = answer(author)[i], answer(check)[i]
        require(
            t
            == dict(
                skill=PLAN["skills"][int(i[1])],
                question=a["question"],
                data=json.loads(a["record_json"]),
                options=a.get("options", {}),
            ),
            "task lineage",
        )
        require(
            (a["label"], a.get("option", "-"), a["rationale"])
            == (key[i]["label"], key[i]["option"], key[i]["rationale"]),
            "key lineage",
        )
        agree = (
            b["clear"]
            and b["label"] == a["label"]
            and (not t["options"] or b["option"] == a["option"])
        )
        require(dict(b, agree=agree) == blind[i], "blind lineage")


def validate_batches(rows, calls):
    expected = set()
    require(set(rows) == {f"{a}{k}{j}" for a, k, j in jobs()}, "batch grid")
    for a, k, j in jobs():
        tag = f"{a}{k}{j}"
        group = rows[tag]
        ids = {i for i in IDS if int(i[1]) == j and not (a == "B" and j == 1)}
        require(set(group) == ids, "eligible records")
        outputs = {
            i: dict(label=r["generated_label"], option=r["option"])
            for i, r in group.items()
            if r["generated_label"] is not None
        }
        if outputs:
            expected.add(tag)
            require(
                calls[tag]["requested_model"] == MODELS[k]
                and answer(calls[tag]) == outputs,
                "fresh batch",
            )
        for i, r in group.items():
            if r["mode"] == "text":
                require(r["generated_label"] == r["label"], "text label")
            elif a != "B":
                require(r["label"] == rows["G0" + str(j)][i]["label"], "graph override")
            if i not in outputs:
                require(r["option"] == "-", "ungenerated interpretation")
    require(expected == set(calls), "call grid")


def reconstruct(rows, calls, tasks):
    """Import a detached copy of the previous release as base.skillgraph."""
    from base.skillgraph import adaptive as baseline
    from .batch import batch

    pending = dict(calls)

    def verify(tag, model, req):
        row = pending.pop(tag)
        require(
            model == row["requested_model"] and digest(req) == row["request_sha256"],
            "request " + tag,
        )
        return answer(row)

    vocab = read(HERE.parent / "core230/labels.json")
    for job in jobs():
        tag = "".join(map(str, job))
        actual = batch(
            job, tasks, PLAN, vocab, read(HERE / "prior.json"), verify, baseline
        )
        require(actual == rows[tag], "batch " + tag)
    require(not pending, "unused calls")


def summarize(items, key, tasks):
    labels = options = joint = needed = 0
    for i, r in items:
        hit = r["label"] == key[i]["label"]
        labels += hit
        need = bool(tasks[i]["options"])
        needed += need
        correct = need and r["option"] == key[i]["option"]
        options += correct
        joint += hit and (not need or correct)
    return dict(
        items=len(items),
        correct=labels,
        options=options,
        needed=needed,
        joint=joint,
        failed=sum(r["status"] == "failed" for i, r in items),
        generated=sum(r["generated_label"] is not None for i, r in items),
    )


def report(replay=False):
    tasks, key, blind, rows = [
        read(HERE / (s + ".json")) for s in ("tasks", "key", "blind", "predictions")
    ]
    calls = ledger(HERE / "calls.jsonl")
    prep = ledger(HERE / "preparation.jsonl")
    validate_sources(tasks, key, blind, prep, calls)
    validate_batches(rows, calls)
    if replay:
        reconstruct(rows, calls, tasks)
    result = dict(
        preparation=usage(prep.values()),
        evaluation=usage(calls.values()),
        arms={},
        paired={},
    )
    for a in PLAN["arms"]:
        items = [
            (i, r) for tag, b in rows.items() if tag.startswith(a) for i, r in b.items()
        ]
        result["arms"][a] = dict(
            full=summarize(items, key, tasks),
            agreed=summarize(
                [(i, r) for i, r in items if blind[i]["agree"]], key, tasks
            ),
            common=summarize([(i, r) for i, r in items if i[1] != "1"], key, tasks),
            by_profile={
                m: summarize(
                    [
                        (i, r)
                        for tag, b in rows.items()
                        if tag.startswith(a + str(k))
                        for i, r in b.items()
                    ],
                    key,
                    tasks,
                )
                for k, m in enumerate(["local"] if a == "G" else MODELS)
            },
            usage=usage(r for tag, r in calls.items() if tag.startswith(a)),
            common_usage=usage(
                r for tag, r in calls.items() if tag.startswith(a) and tag[-1] != "1"
            ),
            modes=dict(Counter(r["mode"] for i, r in items)),
        )
        if a == "A":
            continue
        differences = Counter()
        for k in range(len(MODELS)):
            for i in IDS:
                other = rows[a + str(0 if a == "G" else k) + i[1]]
                if i not in other:
                    continue
                target = key[i]["label"]
                differences[
                    (rows["A" + str(k) + i[1]][i]["label"] == target)
                    - (other[i]["label"] == target)
                ] += 1
        result["paired"][a] = dict(
            wins=differences[1], ties=differences[0], losses=differences[-1]
        )
    return result


if __name__ == "__main__":
    print(json.dumps(report("--reconstruct" in sys.argv), indent=2))
