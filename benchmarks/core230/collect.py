"""Pack finished decision files and minimal usage evidence, without sending model requests."""

import argparse
from pathlib import Path

from . import run
from .audit import gateway_match, verify_receipts, verify_trial
from .score import ARMS, index, load, required


def ledger(rows, events):
    unused = [e for e in events if e.get("model") == run.PLAN["strong"]]
    result = []
    for (i, arm), r in sorted(rows.items()):
        if arm != "S":
            continue
        call = r["calls"][0]
        matches = [e for e in unused if gateway_match(call, e)]
        required(matches, f"no usage event for {i}")
        duration = (call["ended_ns"] - call["started_ns"]) / 1e6
        event = min(matches, key=lambda e: abs(duration - e["latency_ms"]))
        unused.remove(event)
        fields = ("ts", "model", "prompt_tokens", "completion_tokens", "latency_ms")
        result.append(dict(id=i, **{f: event[f] for f in fields}))
    verify_receipts(rows, result)
    return result


def pack(root, dest, gateway):
    tasks = run.read_tasks()
    rows = index(load(root), [t["id"] for t in tasks])
    trial = run.Trial()
    for task in tasks:
        for arm in ARMS:
            verify_trial(trial, task, rows[task["id"], arm])
    events = ledger(rows, load(gateway))
    dest.mkdir(exist_ok=True, parents=True)
    for name, records in [
        ("predictions", [rows[k] for k in sorted(rows)]),
        ("gateway", events),
    ]:
        with (dest / (name + ".jsonl")).open("x", encoding="utf-8") as f:
            for r in records:
                f.write(run.encode(r) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("dest", type=Path)
    parser.add_argument("--usage", type=Path, required=True)
    a = parser.parse_args()
    pack(a.root, a.dest, a.usage)
