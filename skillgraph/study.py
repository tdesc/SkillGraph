"""Offline v4 paired scoring. Only the scoring side reads author labels."""

from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path

from .bench_v4 import encode, interpret, packet, usage


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def unique_pairs(items):
    result = {}
    for name, value in items:
        require(name not in result, "duplicate JSON key")
        result[name] = value
    return result


def read(path):
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_pairs)


def ledger(path):
    rows = {}
    starts = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        r = json.loads(line, object_pairs_hook=unique_pairs)
        tag = r["job"]
        require(tag not in rows, "duplicate call")
        require(r["started_ns"] not in starts, "reused start timestamp")
        require(0 < r["started_ns"] < r["ended_ns"], "invalid timing")
        require(
            r["status"] == "ok" and "turn.completed" in r["event_types"],
            "incomplete call",
        )
        starts.add(r["started_ns"])
        rows[tag] = r
    require(rows, "empty ledger")
    return rows


def batches(root):
    core = root.parent / "core230"
    questions = read(core / "tasks.json")
    new = read(root / "composition.json")
    require(
        [r["id"] for r in questions] == [f"T{i:03}" for i in range(1, 231)], "Core grid"
    )
    require(
        [r["id"] for r in new] == [f"C{i:02}" for i in range(1, 31)], "composition grid"
    )
    singles = [
        dict(
            id=q["id"],
            question=q["question"],
            records={"a": q["data"]},
            options={"a": ["-" if v == "unsupported" else v for v in q["options"]]},
        )
        for q in questions
    ]
    for suite, items, n, arms in [
        ("core", singles, 23, "ATFV"),
        ("compose", new, 10, "ATFMV"),
    ]:
        for i in range(0, len(items), n):
            yield suite, f"{suite}-{i // n:02}", arms, items[i : i + n]


def keys(root):
    result = read(root / "key.json")
    require(len(result) == 30, "missing composition key")
    for i, k in read(root.parent / "core230/key.json").items():
        unsupported = k["answer"] == "unsupported"
        result[i] = dict(
            labels={"a": "-" if unsupported else k["answer"]},
            route={"a": "-" if unsupported else k["skill"]},
            unanswered=unsupported,
            skill=k["skill"],
            reason=k["reason"],
        )
    require(len(result) == 260, "missing keys")
    return result


def decisions(row, items):
    """Reject ambiguous batch envelopes. A malformed cell never shifts later cells."""
    try:
        replies = json.loads(row["raw_text"], object_pairs_hook=unique_pairs)
        require(
            isinstance(replies, dict)
            and set(replies) == {str(i + 1) for i in range(len(items))},
            "batch envelope",
        )
    except (ValueError, TypeError):
        replies = {}
    for j, item in enumerate(items, 1):
        choice = replies.get(str(j))
        yield dict(
            id=item["id"],
            group=row["group"],
            model=row["requested_model"],
            arm=row["arm"],
            choice=choice,
            **interpret(item, row["arm"], choice),
        )


def check_batch(row, model, group, arm, request):
    require(
        (row["requested_model"], row["group"], row["arm"]) == (model, group, arm),
        "call identity",
    )
    require(row["served_model"] in (None, model), "served model mismatch")
    blob = encode(request).encode()
    full = request["system"].encode() + b"\n\nPUBLIC REQUEST:\n" + blob
    require(row["request_sha256"] == sha256(blob).hexdigest(), "request digest")
    require(row["submitted_prompt_sha256"] == sha256(full).hexdigest(), "prompt digest")


def compare(rows, left, right):
    by_id = {
        a: {r["id"]: r["correct"] for r in rows if r["arm"] == a} for a in (left, right)
    }
    lhs, rhs = by_id[left], by_id[right]
    require(lhs and lhs.keys() == rhs.keys(), "unpaired rows")
    wins = sum(lhs[i] and not rhs[i] for i in lhs)
    losses = sum(rhs[i] and not lhs[i] for i in lhs)
    return dict(
        wins=wins,
        ties=len(lhs) - wins - losses,
        losses=losses,
        delta_pp=round(100 * (wins - losses) / len(lhs), 3),
    )


def stats(rows, calls):
    correct = sum(r["correct"] for r in rows)
    costs = usage(calls)
    tokens = costs["total_tokens"]
    answerable = [r for r in rows if not r["expected_missing"]]
    missing = [r for r in rows if r["expected_missing"]]
    result = dict(
        items=len(rows),
        correct=correct,
        percent=round(100 * correct / len(rows), 2),
        fully_supported_correct=sum(r["correct"] for r in answerable),
        missing_fact_correct=sum(r["correct"] for r in missing),
        missing_flag_hits=sum(r["unanswered"] is True for r in missing),
        false_abstentions=sum(r["unanswered"] is True for r in answerable),
        statuses=dict(Counter(r["status"] for r in rows)),
        **costs,
        seconds=round(sum(c["ended_ns"] - c["started_ns"] for c in calls) / 1e9, 3),
        tokens_per_correct=round(tokens / correct, 2)
        if correct and tokens is not None
        else None,
    )
    if rows[0]["arm"] in "FMV":
        result.update(
            exact_calls=sum(r["route_correct"] for r in rows),
            route_and_flag=sum(
                r["route_correct"] and r["unanswered"] == r["expected_missing"]
                for r in rows
            ),
            exact_route_wrong_answer=sum(
                r["route_correct"]
                and not r["correct"]
                and r["unanswered"] == r["expected_missing"]
                for r in rows
            ),
        )
    return result


def score(root, call_path=None):
    """Read public files as data. Never load Python from the supplied directory."""
    root = Path(root)
    models = read(root / "plan.json")["models"]
    require(len(set(models)) == len(models) == 4, "model grid")
    calls = ledger(call_path or root / "calls.jsonl")
    require(len(calls) == 220, "expected 220 distinct calls")
    key = keys(root)
    by_model = defaultdict(list)
    by_arm = defaultdict(list)
    details = []
    for suite, group, arms, items in batches(root):
        for arm in arms:
            request = packet(items, arm, group)
            for model in models:
                tag = f"{group}-{arm}-{model}"
                require(tag in calls, "missing call " + tag)
                call = calls[tag]
                check_batch(call, model, group, arm, request)
                by_arm[suite, model, arm].append(call)
                for row in decisions(call, items):
                    k = key[row["id"]]
                    row.update(
                        expected_missing=k["unanswered"],
                        correct=row["labels"] == k["labels"]
                        and row["unanswered"] == k["unanswered"],
                        route_correct=row["route"] == k["route"]
                        if arm in "FMV"
                        else None,
                    )
                    by_model[suite, model].append(row)
                    details.append(row)
    report = dict(
        measured=usage(calls.values()),
        authoring=usage(read(root / "authors.json")),
        served_ids_observed=sum(r["served_model"] is not None for r in calls.values()),
        wall_seconds=round(
            (
                max(r["ended_ns"] for r in calls.values())
                - min(r["started_ns"] for r in calls.values())
            )
            / 1e9,
            3,
        ),
        decisions=len(details),
    )
    for suite, arms in [("core", "ATFV"), ("compose", "ATFMV")]:
        report[suite] = {}
        for model in models:
            rows = by_model[suite, model]
            report[suite][model] = dict(
                arms={
                    a: stats(
                        [r for r in rows if r["arm"] == a], by_arm[suite, model, a]
                    )
                    for a in arms
                },
                pairs={"V-" + a: compare(rows, "V", a) for a in arms if a != "V"},
            )
    return report, details
