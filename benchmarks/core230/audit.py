"""Offline verification. Never generates predictions or contacts a model."""

from collections import defaultdict
from datetime import datetime
import hashlib
import json
import random

from jsonschema import validate
from skillgraph import core
from skillgraph.compiler import load_yaml

from . import run
from .score import ARMS, HERE, dataset, index, load, read, required

ROOT = HERE.parents[1]


def verify_manifest(*, archive_only=False):
    manifest = (HERE / "lock.sha256").read_text().splitlines()
    if archive_only:
        manifest = [
            entry
            for entry in manifest
            if entry.split("  ", 1)[1].startswith("benchmarks/core230/")
        ]
    for entry in manifest:
        sha, rel = entry.split("  ", 1)
        required(
            hashlib.sha256((ROOT / rel).read_bytes()).hexdigest() == sha,
            f"hash mismatch {rel}",
        )
    return len(manifest)


def original_hash(rows):
    return run.digest(json.dumps(rows, ensure_ascii=False, indent=2) + "\n")


def author_check(tasks, key):
    """Undo ID replacement, order and option shuffling to check the original files."""
    groups = defaultdict(list)
    for t in tasks:
        k = key[t["id"]]
        source = k["author_id"]
        q = dict(id=source, question=t["question"], data=t["data"])
        a = dict(id=source, skill=k["skill"], answer=k["answer"], reason=k["reason"])
        groups[source[0]].append((q, a))
    required(set(groups) == set("abc"), "author batches")
    original = []
    for i, letter in enumerate("abc"):
        rows = sorted(groups[letter], key=lambda pair: pair[0]["id"])
        qs, ks = zip(*rows)
        required(
            [original_hash(qs), original_hash(ks)]
            == read("authors.json")[f"author{i}"],
            "original author records",
        )
        original.extend(rows)
    rng = random.Random(run.PLAN["seed"])
    rng.shuffle(original)
    vocab = read("labels.json")
    for (_, k), t in zip(original, tasks, strict=True):
        options = vocab[k["skill"]].copy()
        rng.shuffle(options)
        required(
            k["id"] == key[t["id"]]["author_id"] and options == t["options"],
            "randomization",
        )


def overlap(tasks):
    known = {
        run.encode(row["input"])
        for name in core.names()
        for row in load_yaml((core.locate(name) / "cases.yaml").read_text())
    }
    known.update(run.encode(t["data"]) for t in read("../agents/tasks.json"))
    return [t["id"] for t in tasks if run.encode(t["data"]) in known]


def verify_trial(trial, task, row):
    """Reconstruct prompt bytes and validate each parsed field against raw output."""
    calls = iter(row["calls"])

    def check(stage, text):
        c = next(calls, None)
        required(c and c["stage"] == stage, "wrong or missing stage")
        required(c["prompt_sha256"] == run.digest(text), "prompt mismatch")
        expected = run.seed_for(task, row["arm"], stage) if row["arm"] != "S" else None
        required(c["seed"] == expected, "incorrect seed")
        required(
            0 < c["output_tokens"] <= run.PLAN["max_tokens"] and c["input_tokens"] > 0,
            "invalid usage",
        )
        required(
            isinstance(c["raw"], str) and c["ended_ns"] > c["started_ns"],
            "invalid call record",
        )
        return c["raw"]

    computed = trial.run(row["arm"], task, check)
    required(next(calls, None) is None, "extra call")
    required(
        computed == {k: v for k, v in row.items() if k not in ("calls", "elapsed_ns")},
        "prediction or graph mismatch",
    )
    required(row["elapsed_ns"] > 0, "missing time")


def gateway_match(call, event):
    ts = datetime.fromisoformat(event["ts"]).timestamp()
    start, end = call["started_ns"] / 1e9, call["ended_ns"] / 1e9
    return (
        event["model"] == run.PLAN["strong"]
        and event["prompt_tokens"] == call["input_tokens"]
        and event["completion_tokens"] == call["output_tokens"]
        and start - 1.1 <= ts <= end + 1.1
        and abs(event["latency_ms"] - 1000 * (end - start)) < 2000
    )


def verify_receipts(rows, events):
    unused = {e["id"]: e for e in events}
    required(
        len(events) == len(unused) == len({(e["ts"], e["latency_ms"]) for e in events}),
        "duplicate gateway receipt",
    )
    for (i, arm), r in rows.items():
        if arm == "S":
            e = unused.pop(i, None)
            required(e and gateway_match(r["calls"][0], e), "wrong gateway receipt")
    required(not unused, "unmatched event")


def audit():
    hashes = verify_manifest()
    tasks, key = dataset()
    author_check(tasks, key)
    required(overlap(tasks) == read("overlap.json"), "overlap mismatch")
    trial = run.Trial()
    rows = index(load(HERE / "predictions.jsonl"), key)
    for t in tasks:
        name = "core/" + key[t["id"]]["skill"]
        validate(t["data"], core.describe(name)["schema"])
        for arm in ARMS:
            verify_trial(trial, t, rows[t["id"], arm])
        for pair in ("AS", "BC", "DEF"):
            required(
                len({rows[t["id"], a]["calls"][0]["prompt_sha256"] for a in pair}) == 1,
                "unpaired first prompts",
            )
    for arms in ("ABCDEF", "S"):
        calls = [
            c
            for j, t in enumerate(tasks)
            for a in (run.order(j) if arms != "S" else "S")
            for c in rows[t["id"], a]["calls"]
        ]
        required(
            all(
                prev["ended_ns"] <= nxt["started_ns"]
                for prev, nxt in zip(calls, calls[1:])
            ),
            "call order",
        )
    events = list(load(HERE / "gateway.jsonl"))
    verify_receipts(rows, events)
    return dict(
        hashes=hashes,
        items=len(tasks),
        decisions=len(rows),
        prompts=sum(len(r["calls"]) for r in rows.values()),
        gateway=len(events),
    )


if __name__ == "__main__":
    print(json.dumps(audit()))
