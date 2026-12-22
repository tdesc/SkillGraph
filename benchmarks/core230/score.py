"""Score finished runs only. Pure Python. No live model or SkillGraph import."""

import argparse
from collections import Counter
import json
from math import comb
from pathlib import Path
import random

HERE = Path(__file__).parent
ARMS = "ABCDEFS"
SLOTS = 230


def read(name):
    return json.loads((HERE / name).read_text())


def required(condition, reason):
    if not condition:
        raise ValueError(reason)


def dataset():
    tasks = read("tasks.json")
    key = read("key.json")
    ids = [t["id"] for t in tasks]
    vocab = read("labels.json")
    required(
        ids == [f"T{i + 1:03}" for i in range(SLOTS)] and set(ids) == set(key),
        "task grid",
    )
    required(len({t["question"] for t in tasks}) == SLOTS, "repeated question")
    required(
        len({json.dumps(t["data"], sort_keys=True) for t in tasks}) == SLOTS,
        "repeated record",
    )
    for t in tasks:
        k = key[t["id"]]
        required(
            sorted(t["options"]) == vocab[k["skill"]] and k["answer"] in t["options"],
            "wrong option set",
        )
    required(len(vocab) == 23, "expected 23 procedures")
    for skill in vocab:
        group = [k for k in key.values() if k["skill"] == skill]
        required(
            len(group) == 10 and sum(k["answer"] == "unsupported" for k in group) == 1,
            "unbalanced author set",
        )
    return tasks, key


def index(records, ids):
    rows = {}
    for r in records:
        pair = (r["id"], r["arm"])
        required(pair not in rows, "duplicate prediction")
        rows[pair] = r
    required(
        set(rows) == {(i, a) for i in ids for a in ARMS},
        "missing or unexpected prediction",
    )
    return rows


def load(path):
    if path.is_file():
        for line in path.read_text().splitlines():
            yield json.loads(line)
    else:
        for folder in ["weak", "strong"]:
            for f in sorted((path / folder).glob("*.json")):
                yield json.loads(f.read_text())


def expected_route(k):
    return "no-tool" if k["answer"] == "unsupported" else k["skill"]


def tally(key, rows, ids, arm):
    return sum(rows[i, arm]["answer"] == key[i]["answer"] for i in ids)


def arm_stats(key, rows, arm, overlap):
    records = [rows[i, arm] for i in key]
    calls = [c for r in records for c in r["calls"]]
    supported = {i for i in key if key[i]["answer"] != "unsupported"}
    unsupported = set(key) - supported
    correct = tally(key, rows, key, arm)
    stats = dict(
        correct=correct,
        percent=round(100 * correct / len(key), 2),
        supported=tally(key, rows, supported, arm),
        unsupported=tally(key, rows, unsupported, arm),
        unseen_inputs=tally(key, rows, set(key) - overlap, arm),
        missing=sum(r["answer"] is None for r in records),
        calls=len(calls),
        input_tokens=sum(c["input_tokens"] for c in calls),
        output_tokens=sum(c["output_tokens"] for c in calls),
        seconds=round(sum(r["elapsed_ns"] for r in records) / 1e9, 3),
        answer_letters=dict(
            Counter(c["raw"].strip() for c in calls if c["stage"] == "answer")
        ),
    )
    if arm not in "AS":
        stats.update(
            exact_route=sum(
                rows[i, arm]["route"] == expected_route(key[i]) for i in key
            ),
            routed_supported=sum(
                rows[i, arm]["route"] == key[i]["skill"] for i in supported
            ),
            abstained_unsupported=sum(
                rows[i, arm]["route"] == "no-tool" for i in unsupported
            ),
            route_counts=dict(Counter(r["route"] or "invalid" for r in records)),
        )
    if arm in "CDEF":
        completed = [r for r in records if r["observation"]["status"] == "ok"]
        good = [
            r
            for r in completed
            if r["observation"]["facts"]["result"] == key[r["id"]]["answer"]
        ]
        stats.update(
            completed=len(completed),
            correct_observation=len(good),
            lost_in_reporting=sum(r["answer"] != key[r["id"]]["answer"] for r in good),
            invalid_input=sum(
                r["observation"]["status"] == "invalid_input" for r in records
            ),
        )
    if arm == "E":
        reviewed = [r for r in records if r["feedback"]]
        stats.update(
            revisions=len(reviewed),
            fixed=sum(
                r["draft"] != r["answer"] == key[r["id"]]["answer"] for r in reviewed
            ),
            regressed=sum(
                r["answer"] != r["draft"] == key[r["id"]]["answer"] for r in reviewed
            ),
        )
    return stats


def comparison(deltas):
    return dict(
        wins=sum(x > 0 for x in deltas),
        ties=deltas.count(0),
        losses=sum(x < 0 for x in deltas),
    )


def sign_test(deltas):
    c = comparison(deltas)
    n = c["wins"] + c["losses"]
    return min(
        1.0, 2 * sum(comb(n, k) for k in range(min(c["wins"], c["losses"]) + 1)) / 2**n
    )


def primary(key, rows, seed):
    def delta(i):
        return int(rows[i, "F"]["answer"] == key[i]["answer"]) - int(
            rows[i, "D"]["answer"] == key[i]["answer"]
        )

    scores = [delta(i) for i in key]
    groups = [
        sum(delta(i) for i in key if key[i]["skill"] == s)
        for s in sorted({k["skill"] for k in key.values()})
    ]
    rng = random.Random(seed)
    bootstrap = sorted(sum(rng.choices(groups, k=len(groups))) for _ in range(20000))
    same = [i for i in key if rows[i, "D"]["route"] == rows[i, "F"]["route"]]
    ok = [i for i in same if rows[i, "F"]["observation"]["status"] == "ok"]

    def pp(x):
        return round(100 * x / len(key), 3)

    return dict(
        delta_pp=pp(sum(scores)),
        items=comparison(scores),
        skills=comparison(groups),
        sign_p=sign_test(groups),
        interval95_pp=[pp(bootstrap[499]), pp(bootstrap[19499])],
        route_agreement=len(same),
        matched_routes=comparison([delta(i) for i in same]),
        same_successful_tool=len(ok),
        same_successful_tool_results=comparison([delta(i) for i in ok]),
    )


def score(path=HERE / "predictions.jsonl"):
    tasks, key = dataset()
    rows = index(load(path), key)
    overlap = set(read("overlap.json"))
    required(len(overlap) == 11 and overlap <= set(key), "overlap set")
    return dict(
        items=len(tasks),
        decisions=len(rows),
        unseen_inputs=len(tasks) - len(overlap),
        uniform_expected_hits=round(sum(1 / len(t["options"]) for t in tasks), 3),
        arms={a: arm_stats(key, rows, a, overlap) for a in ARMS},
        primary=primary(key, rows, read("plan.json")["seed"]),
        skills={
            s: {
                a: tally(key, rows, [i for i in key if key[i]["skill"] == s], a)
                for a in ARMS
            }
            for s in sorted(read("labels.json"))
        },
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--path", type=Path, default=HERE / "predictions.jsonl")
    print(json.dumps(score(parser.parse_args().path), indent=2))
