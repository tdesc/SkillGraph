"""Recompute the paired experiment with the standard library only."""

import argparse
from collections import Counter
import hashlib
import json
from math import comb
from pathlib import Path

HERE = Path(__file__).parent
PLAN = json.loads((HERE / "plan.json").read_text())
ARMS = tuple(PLAN["arms"])


def validate_lock():
    for record in (HERE / "lock.sha256").read_text().splitlines():
        expected, name = record.split(maxsplit=1)
        p = HERE.parents[1] / name
        if hashlib.sha256(p.read_bytes()).hexdigest() != expected:
            raise ValueError(f"Changed experiment input: {name}")


def sign_test(wins, losses):
    n = wins + losses
    return min(1.0, 2 * sum(comb(n, k) for k in range(min(wins, losses) + 1)) / 2**n)


def compare(a, b, batch):
    if len(a) != len(b) or len(a) % batch:
        raise ValueError("Unpaired cases")
    delta = [int(x) - int(y) for x, y in zip(a, b)]
    groups = [sum(delta[i : i + batch]) for i in range(0, len(delta), batch)]

    def counts(values):
        return dict(
            wins=sum(x > 0 for x in values),
            ties=values.count(0),
            losses=sum(x < 0 for x in values),
        )

    g = counts(groups)
    return dict(
        items=counts(delta),
        batches=g,
        delta_correct=sum(delta),
        p_batch=sign_test(g["wins"], g["losses"]),
    )


def load_records(source):
    if source.is_dir():
        raw = [json.loads(p.read_text()) for p in sorted(source.glob("*.json"))]
    else:
        raw = [json.loads(line) for line in source.read_text().splitlines()]
    records = {}
    for entry in raw:
        if "index" in entry:
            entry["batch"] = entry.pop("index")
            entry["rows"] = [entry.pop("row")]
        pair = (entry["arm"], entry["batch"])
        if pair in records:
            raise ValueError("Duplicate arm and index")
        records[pair] = entry
    return records


def score(folder, single=False):
    validate_lock()
    items = json.loads((HERE / "tasks.json").read_text())
    key = json.loads((HERE / "key.json").read_text())
    ids = [i["id"] for i in items]
    if len(set(ids)) != 30 or set(ids) != set(key):
        raise ValueError("Task IDs do not match")
    groups = Counter(k["route"] for k in key.values())
    if len(groups) != 5 or set(groups.values()) != {6}:
        raise ValueError("Expected five groups of six")
    size = 1 if single else PLAN["batch"]
    batches = range(len(items) // size)
    expected = {(a, b) for a in ARMS for b in batches}
    records = load_records(folder)
    if set(records) != expected:
        raise ValueError("Missing or unexpected predictions")
    prompts = {}
    hits = {}
    summary = {}
    for arm in ARMS:
        rows = []
        calls = []
        for b in batches:
            data = records[arm, b]
            if (data["arm"], data["batch"]) != (arm, b) or [
                r["id"] for r in data["rows"]
            ] != ids[b * size : (b + 1) * size]:
                raise ValueError("Mismatched batch")
            stages = ["answer"] if arm in "ABS" else ["route", "answer"]
            if arm == "E" and any(r["feedback"] for r in data["rows"]):
                stages.append("feedback")
            if [r["stage"] for r in data["calls"]] != stages:
                raise ValueError("Unexpected call stages")
            prompts[arm, b] = [r["prompt_sha256"] for r in data["calls"]]
            rows.extend(data["rows"])
            calls.extend(data["calls"])
        gold = [key[i] for i in ids]
        hits[arm] = [r["answer"] == k["answer"] for r, k in zip(rows, gold)]

        def hits_by_group(route):
            return sum(ok for ok, k in zip(hits[arm], gold) if k["route"] == route)

        result = dict(
            correct=sum(hits[arm]),
            missing=sum(r["answer"] is None for r in rows),
            by_route={g: hits_by_group(g) for g in sorted(groups)},
            calls=len(calls),
            input_tokens=sum(r["input_tokens"] for r in calls),
            output_tokens=sum(r["output_tokens"] for r in calls),
        )
        if arm in "CDE":
            result.update(
                route_correct=sum(r["route"] == k["route"] for r, k in zip(rows, gold)),
                use_graph_result_when_available=sum(
                    (
                        r["observation"]["facts"]["result"]
                        if (r["observation"] or {}).get("status") == "ok"
                        else r["answer"]
                    )
                    == k["answer"]
                    for r, k in zip(rows, gold)
                ),
                invalid_route=sum(r["route"] is None for r in rows),
                abstained_on_unsupported=sum(
                    k["route"] == "none" and r["route"] == "none"
                    for r, k in zip(rows, gold)
                ),
                selected_graph=sum(r["observation"] is not None for r in rows),
                valid_graph=sum(
                    (r["observation"] or {}).get("status") == "ok" for r in rows
                ),
                correct_graph=sum(
                    k["route"] != "none"
                    and r["route"] == k["route"]
                    and (r["observation"] or {}).get("facts", {}).get("result")
                    == k["answer"]
                    for r, k in zip(rows, gold)
                ),
                correct_graph_misreported=sum(
                    r["route"] == k["route"]
                    and not ok
                    and (r["observation"] or {}).get("facts", {}).get("result")
                    == k["answer"]
                    for r, k, ok in zip(rows, gold, hits[arm])
                ),
            )
        if arm == "E":
            result.update(
                flagged=sum(bool(r["feedback"]) for r in rows),
                fixes=sum(
                    r["draft"] != k["answer"] and ok
                    for r, k, ok in zip(rows, gold, hits[arm])
                ),
                regressions=sum(
                    r["draft"] == k["answer"] and not ok
                    for r, k, ok in zip(rows, gold, hits[arm])
                ),
            )
        summary[arm] = result
    for b in batches:
        if prompts["A", b] != prompts["S", b]:
            raise ValueError("Different no-skill prompts")
        if prompts["D", b][0] != prompts["E", b][0]:
            raise ValueError("Different guided routing prompts")
    return dict(
        arms=summary,
        paired={
            a + "-" + b: compare(hits[a], hits[b], size)
            for a, b in ("ES", "SA", "BA", "CB", "DC", "ED", "EA")
        },
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--single", action="store_true")
    args = parser.parse_args()
    path = args.out or HERE / ("single.jsonl" if args.single else "primary.jsonl")
    print(json.dumps(score(path, args.single), indent=2))
