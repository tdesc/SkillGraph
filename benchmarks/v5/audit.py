"""Rebuild every prompt including second-stage inputs. No inference on audit."""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path

from skillgraph import bench_v5, study, study_v5
from .collect import HERE, PROFILES, authors, encode
from .prepare import cases, judges, ledger
from .trial import guarded, lock, outcomes, packets, predictions


def check(row, model, packet):
    payload = encode(packet)
    full = packet["system"] + "\n\nPUBLIC REQUEST:\n" + payload
    study.require(row["requested_model"] == model, "profile changed")
    for value, field in [
        (payload, "request_sha256"),
        (full, "submitted_prompt_sha256"),
    ]:
        study.require(
            sha256(value.encode()).hexdigest() == row[field], "request changed"
        )
    study.require(
        set(row["event_types"])
        == {"thread.started", "turn.started", "item.completed", "turn.completed"},
        "unexpected event types",
    )


def audit(raw, frozen):
    tasks, key = cases(raw)
    fixtures = bench_v5.assignments(tasks)
    study.require(lock(tasks, fixtures, raw) == frozen, "changed preregistration")
    jobs = authors() + judges(tasks)
    study.require(
        max(raw[tag]["ended_ns"] for tag, _, _ in authors())
        < min(raw[tag]["started_ns"] for tag, _, _ in judges(tasks)),
        "judging overlap",
    )
    adaptive = guarded(tasks, fixtures, "adaptive")
    for i in range(len(PROFILES)):
        jobs.extend(packets(tasks, fixtures, i))
        jobs.extend(outcomes(adaptive, i, "adaptive"))
        jobs.extend(outcomes(predictions(raw, i, fixtures), i, "text"))
    study.require(
        {j[0] for j in jobs} == set(raw) and len(jobs) == len(raw), "unexpected batch"
    )
    for tag, model, packet in jobs:
        check(raw[tag], model, packet)
    return tasks, key


def save(name, value):
    (HERE / name).write_text(
        json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--collect",
        action="store_true",
        help="Pack a completed local campaign into this checkout",
    )
    args = parser.parse_args()
    if args.collect:
        raw = ledger()
        frozen = study.read(Path(os.environ["R"]) / "freeze.json")
        tasks, key = audit(raw, frozen)
        save("tasks.json", tasks)
        save("key.json", key)
        save("profiles.json", PROFILES)
        save("freeze.json", frozen)
        (HERE / "calls.jsonl").write_text(
            "".join(encode(raw[k]) + "\n" for k in sorted(raw))
        )
        save(
            "manifest.json",
            {
                name: sha256((HERE / name).read_bytes()).hexdigest()
                for name in [
                    "calls.jsonl",
                    "tasks.json",
                    "key.json",
                    "profiles.json",
                    "vocab.json",
                    "freeze.json",
                ]
            },
        )
    else:
        raw = study.ledger(HERE / "calls.jsonl")
        tasks, key = audit(raw, study.read(HERE / "freeze.json"))
        study.require(PROFILES == study.read(HERE / "profiles.json"), "profile changed")
        study.require(
            tasks == study.read(HERE / "tasks.json")
            and key == study.read(HERE / "key.json"),
            "tasks changed",
        )
    report, details = study_v5.score(HERE)
    previous = {
        encode(t["data"]) for t in study.read(HERE.parent / "core230/tasks.json")
    }
    new = {k for k, t in tasks.items() if encode(t["data"]) not in previous}
    report["novel_inputs"] = len(new)
    for arm, a in report["arms"].items():
        a["novel"] = bench_v5.summarize(
            [r["metrics"] for r in details if r["arm"] == arm and r["id"] in new]
        )
    if args.collect:
        save("results.json", report)
    else:
        study.require(
            report == study.read(HERE / "results.json"), "published scores changed"
        )
    print(f"Verified {len(raw)} calls, {len(tasks)} tasks, {len(details)} paired rows")


if __name__ == "__main__":
    main()
