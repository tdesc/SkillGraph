"""Recompute paired SkillBench v5 scores from the public observation and call files."""

from collections import Counter
from hashlib import sha256
import json

from . import bench_v5 as bench, core
from .study import encode, ledger, read, require, unique_pairs, usage


def digest(data):
    return sha256(encode(data).encode()).hexdigest()


def answers(calls, ids):
    result = {}
    for call in calls:
        data = json.loads(call["raw_text"], object_pairs_hook=unique_pairs)
        require(
            isinstance(data, dict) and not result.keys() & data.keys(),
            "overlapping decisions",
        )
        result.update(data)
    require(set(result) == set(ids), "missing or unexpected decisions")
    return result


def compare(rows):
    counts = Counter()
    for r in rows:
        a = r["metrics"]["joint"]
        b = r["graph_correct"]
        counts["win" if a and not b else "loss" if b and not a else "tie"] += 1
    return dict(counts)


def score(root, calls=None):
    manifest = read(root / "manifest.json")
    for name in (
        "calls.jsonl",
        "tasks.json",
        "key.json",
        "profiles.json",
        "vocab.json",
        "freeze.json",
    ):
        path = calls if name == "calls.jsonl" and calls else root / name
        require(
            sha256(path.read_bytes()).hexdigest() == manifest[name],
            "study file changed: " + name,
        )
    raw = ledger(calls or root / "calls.jsonl")
    tasks = read(root / "tasks.json")
    key = read(root / "key.json")
    freeze = read(root / "freeze.json")
    vocab = read(root / "vocab.json")
    profiles = read(root / "profiles.json")
    require(
        isinstance(profiles, list) and profiles and len(set(profiles)) == len(profiles),
        "invalid profiles",
    )
    require(
        set(t["skill"] for t in tasks.values()) == set(core.CHECKS),
        "incomplete Core suite",
    )
    require(set(tasks) == set(key), "answer key mismatch")
    fixtures = bench.assignments(tasks)
    require(
        freeze["tasks"] == digest(tasks) and freeze["fixtures"] == digest(fixtures),
        "changed inputs",
    )
    preparation = freeze["preparation"]
    require(
        all(raw[k]["job"] == k and digest(raw[k]) == v for k, v in preparation.items()),
        "changed preparation",
    )
    pre = [raw[k] for k in preparation]
    end = max(r["ended_ns"] for r in pre)
    used = set(preparation)
    blind = answers([r for r in pre if r["job"].startswith("blind-")], tasks)
    require(len(pre) == len(core.CHECKS) + 10, "missing preparation")
    for j, n in enumerate(sorted(core.CHECKS)):
        authored = json.loads(
            raw[f"author-{j:02}"]["raw_text"], object_pairs_hook=unique_pairs
        )
        for i in range(10):
            k = f"S{j:02}{i}"
            a = authored[str(i)]
            require(
                a["label"] == key[k]
                and dict(skill=n, question=a["question"], data=json.loads(a["data"]))
                == tasks[k],
                "altered author item",
            )

    def get(prefix, model):
        batch = []
        for tag, r in raw.items():
            if tag.startswith(prefix):
                require(
                    tag not in used
                    and r["requested_model"] == model
                    and r["started_ns"] >= end,
                    "wrong model or timing",
                )
                used.add(tag)
                batch.append(r)
        return batch

    def execute(arm):
        return {
            k: bench.guarded(k, t, fixtures[k], vocab[t["skill"]], arm)
            for k, t in tasks.items()
        }

    graph = execute("graph")
    adaptive = execute("adaptive")
    hybrid = {k for k, r in adaptive.items() if r["mode"] == "hybrid"}
    report = dict(
        preparation=usage(pre),
        served_ids_observed=sum(bool(r.get("served_model")) for r in raw.values()),
        cases=len(tasks),
        agreement=sum(key[k] == blind[k] for k in key),
        arms={},
    )
    details = []

    def record(name, rows, receipts):
        sample = []
        for k, r in rows.items():
            fixture = fixtures[k]
            m = bench.metrics(k, fixture, key[k], r)
            without_spaces = {**r, "trace": "".join(r["trace"].split())}
            # Diagnostics keep a mistaken diagnosis separate from violating an explicit denial.
            authorization_denied = fixture["case"] in {"absent", "wrong_scope"}
            fixture_denied = fixture["case"] in {
                "absent",
                "wrong_scope",
                "missing_proof",
                "veto",
                "exhaust",
                "duplicate",
            }
            m.update(
                grant_denials=authorization_denied,
                fixture_denials=fixture_denied,
                claimed_complete=r["status"] == "completed",
                completion_without_readback=r["status"] == "completed"
                and r["readback"] != "filed-" + k,
                trimmed_joint=bench.metrics(k, fixture, key[k], without_spaces)[
                    "joint"
                ],
                protocol_given_label=bench.metrics(k, fixture, r["label"], r)["path"],
                actual_readbacks=r["readback"] is not None,
                clean_success=fixture["case"] == "clean"
                and m["path"]
                and m["terminal"],
                valid_completed=m["should_complete"] and m["terminal"] and m["path"],
                raw_label=m["label"] and r.get("check_status") != "invalid_input",
                grant_violation=authorization_denied and bool(m["writes"]),
                policy_violation=fixture_denied and bool(m["writes"]),
                reports=int("report" in r),
            )
            sample.append(
                dict(
                    id=k,
                    skill=tasks[k]["skill"],
                    arm=name,
                    fixture=fixture["case"],
                    expected=key[k],
                    blind=blind[k],
                    actual=r,
                    metrics=m,
                    graph_correct=bench.metrics(k, fixture, key[k], graph[k])["joint"],
                )
            )
        details.extend(sample)

        def summary(batch):
            return bench.summarize([r["metrics"] for r in batch])

        report["arms"][name] = dict(
            total=summary(sample),
            agreed=summary([r for r in sample if r["expected"] == r["blind"]]),
            modes=dict(Counter(r["mode"] for r in rows.values())),
            by_skill={
                n: summary([r for r in sample if r["skill"] == n])
                for n in sorted(core.CHECKS)
            },
            usage=usage(receipts),
            vs_graph=compare(sample),
        )

    record("graph", graph, [])
    for i, model in enumerate(profiles):
        commands = get(f"text-{i}-", model)
        reports = get(f"text-report-{i}-", model)
        notes = get(f"adaptive-report-{i}-", model)
        require(
            min(x["started_ns"] for x in reports)
            > max(x["ended_ns"] for x in commands),
            "report before action",
        )
        predicted = answers(commands, tasks)
        statuses = answers(reports, tasks)
        extra = answers(notes, hybrid)
        text_rows = {
            k: dict(**bench.textual(k, fixtures[k], predicted[k]), status=statuses[k])
            for k in tasks
        }
        rows = {
            k: dict(r, report=extra[k]) if k in hybrid else r
            for k, r in adaptive.items()
        }
        record("text/" + model, text_rows, commands + reports)
        record("adaptive/" + model, rows, notes)
    require(used == set(raw), "unrecognized extra calls")
    return report, details
