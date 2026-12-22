"""Reconstruct the archived author batches, randomization, choices and local decisions."""

from hashlib import sha256
import json
import random

from skillgraph import core, study, v4
from skillgraph.engineering import CHECKS
from skillgraph.study import read, require
from .trial import HERE, PLAN, jobs


def check_files():
    manifest = read(HERE / "lock.json")
    for path, expected in manifest.items():
        file = HERE.parents[1] / path
        require(
            file.resolve().is_relative_to(HERE.parents[1].resolve()), "outside study"
        )
        require(sha256(file.read_bytes()).hexdigest() == expected, "changed " + path)
    return len(manifest)


def author_check():
    source = read(HERE / "authoring.json")
    receipts = read(HERE / "authors.json")
    vocab = read(HERE.parent / "core230/labels.json")
    require(len(source) == len(receipts) == 3, "author batch count")
    pairs = []
    for j, (batch, receipt) in enumerate(zip(source, receipts, strict=True)):
        request = batch["request"].encode()
        response = batch["response"].encode()
        require(
            sha256(request).hexdigest() == receipt["request_sha256"], "author request"
        )
        require(
            sha256(response).hexdigest() == receipt["body_sha256"], "author response"
        )
        task = json.loads(request)
        require(
            "examples" not in task and "predictions" not in task,
            "unexpected author input",
        )
        full = task["system"].encode() + b"\n\nPUBLIC REQUEST:\n" + request
        require(
            sha256(full).hexdigest() == receipt["submitted_prompt_sha256"],
            "author submission",
        )
        for i, row in json.loads(response).items():
            data, route, labels, choices = {}, {}, {}, {}
            spec = task["assignments"][i]
            for k, name in zip("abc", spec["records"], strict=True):
                x = json.loads(row[k]["data_json"])
                CHECKS[name][0].model_validate(x)
                data[k] = x
                asked = k in spec["requested"]
                route[k] = name if asked else "-"
                labels[k] = row[k]["decision"]
                choices[k] = ["-" if v == "unsupported" else v for v in vocab[name]]
                require(
                    labels[k] in choices[k] and (labels[k] != "-") == asked,
                    "inconsistent author label",
                )
            pairs.append(
                (
                    dict(question=row["question"], records=data, options=choices),
                    dict(
                        author=j,
                        source=i,
                        reason=row["reason"],
                        route=route,
                        labels=labels,
                        unanswered="?" in spec["requested"],
                    ),
                )
            )
    rng = random.Random(PLAN["seed"])
    rng.shuffle(pairs)
    cases = []
    key = {}
    for i, (case, k) in enumerate(pairs, 1):
        for choices in case["options"].values():
            rng.shuffle(choices)
        name = f"C{i:02}"
        cases.append(dict(id=name, **case))
        key[name] = k
    require(
        cases == read(HERE / "composition.json") and key == read(HERE / "key.json"),
        "author reconstruction",
    )
    return len(cases)


def diagnostic():
    reference = study.keys(HERE)
    records = set()
    questions = set()
    mismatches = []
    tasks = 0
    eligible = 0
    checked = 0
    for suite, group, arms, items in study.batches(HERE):
        for t in items:
            tasks += 1
            questions.add(t["question"])
            k = reference[t["id"]]
            options = v4.candidates(t["records"])
            for slot, x in t["records"].items():
                records.add(study.encode(x))
                eligible += len(options[slot]) == 1
                name = k["route"][slot]
                if name == "-":
                    continue
                require(name in options[slot], "missing reference candidate")
                result = core.compile_core("core/" + name).invoke({"input": x})
                label = result["facts"]["result"]
                checked += 1
                if label != k["labels"][slot]:
                    mismatches.append(
                        dict(
                            id=t["id"],
                            slot=slot,
                            skill=name,
                            author=k["labels"][slot],
                            graph=label,
                        )
                    )
    require(tasks == len(questions) == 260 and len(records) == 320, "repeated items")
    return dict(
        items=tasks,
        unique_records=len(records),
        single_schema=eligible,
        reference_calls=checked,
        disagreements=mismatches,
    )


def audit():
    hashes = check_files()
    authored = author_check()
    calls = study.ledger(HERE / "calls.jsonl")
    require(list(calls) == [tag for tag, *_ in jobs()], "call grid")
    require(
        max(x["ended_ns"] for x in read(HERE / "authors.json"))
        < min(x["started_ns"] for x in calls.values()),
        "timing",
    )
    times = sorted(
        (r[k], delta)
        for r in calls.values()
        for k, delta in [("started_ns", 1), ("ended_ns", -1)]
    )
    inflight = peak = 0
    for _, change in times:
        inflight += change
        peak = max(peak, inflight)
    require(peak <= 2, "concurrency")
    report, details = study.score(HERE)
    require(report == read(HERE / "results.json"), "reported scores")
    require(len(details) == 4280, "wrong decision grid")
    return dict(
        hashes=hashes,
        authored=authored,
        peak=peak,
        calls=len(calls),
        decisions=len(details),
        **diagnostic(),
    )


if __name__ == "__main__":
    print(json.dumps(audit(), indent=2))
