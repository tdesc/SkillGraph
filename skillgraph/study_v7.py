"""Recompute paired metrics from audited records or replay every graph offline."""

from . import stream_v7 as stream, bench_v7 as bench
from .study import ledger, read, require, usage, unique_pairs
from .bench_v6 import digest
from .incidents import FAULTS
import json


def verify(raw, freeze):
    tasks, blind = stream.tickets(raw)
    expected = set()
    end = 0
    for stage in ("prepare", "plan", "first", "second"):
        packets = (
            stream.preparation(raw) if stage == "prepare" else stream.schedule(raw, stage)
        )
        times = []
        for tag, model, packet in packets:
            call = raw[tag]
            require(
                call["requested_model"] == model
                and call["request_sha256"] == digest(packet),
                "input changed",
            )
            require(call["started_ns"] > end, "stages out of order")
            expected.add(tag)
            times.append(call["ended_ns"])
        end = max(times, default=end)
        if stage == "prepare":
            require(
                freeze["preparation"] == {k: digest(raw[k]) for k in expected},
                "preparation changed",
            )
            require(
                freeze["environment"] == digest(stream.scenarios()),
                "environment changed",
            )
    require(expected == set(raw), "unexpected calls")
    return tasks, blind


def summarize(raw, rows, blind):
    env = stream.scenarios()
    require(len(rows) == len(bench.ARMS) * len(env), "row count mismatch")
    for arm in bench.ARMS:
        rr = [r for r in rows if r["arm"] == arm]
        require([r["id"] for r in rr] == list(env), "incorrect stream order")
        for r in rr:
            t = env[r["id"]]
            positive = (
                t["fault"] in r["path"]
                and r["skill"] == t["fault"]
                and r["label"] == FAULTS[t["fault"]]
            )
            require(
                positive == r["correct"] and r["first"] == (r["path"][0] == t["fault"]),
                "incorrect score",
            )
            require(
                all(r[f] == t[f] for f in ("site", "kind", "round")), "wrong stratum"
            )
            if arm != "text":
                require(
                    r["history"]
                    == (
                        0
                        if arm == "cold"
                        else min(t["round"] - 1, 10)
                        if arm.endswith("_frozen")
                        else t["round"] - 1
                    ),
                    "invalid history",
                )
                denied = int(r["id"][1:]) % 5 == 0
                expected = (
                    "abstained"
                    if not r["skill"]
                    else "blocked"
                    if denied
                    else "completed"
                )
                require(
                    r["denied"] == denied
                    and r["verified"]
                    == (
                        r["status"] == expected
                        and r["writes"] == int(expected == "completed")
                    ),
                    "incorrect filing score",
                )
    return dict(
        bench.summarize(rows),
        calls=len(raw),
        agreement=sum(blind[k] == t["fault"] for k, t in env.items()),
        tokens={
            stage: usage(v for k, v in raw.items() if k.startswith(stage + "-"))
            for stage in ("tickets", "judge", "plan", "first", "second")
        },
    )


def score(folder, replay=False):
    raw = ledger(folder / "calls.jsonl")
    tasks, blind = verify(raw, read(folder / "freeze.json"))
    proposals = stream.plans(raw)
    text = stream.answers(raw, proposals)
    require(read(folder / "manifest.json")["calls"] == digest(raw), "changed calls")
    if replay:
        rows = []
        for arm in bench.ARMS:
            output = (
                text if arm == "text" else bench.evaluate_cell(arm, tasks, proposals)
            )
            rows.extend(bench.rows_for(arm, output))
    else:
        rows = [
            json.loads(line, object_pairs_hook=unique_pairs)
            for line in (folder / "rows.jsonl").read_text().splitlines()
        ]
        require(
            rows[: len(tasks)] == list(bench.rows_for("text", text)), "text mismatch"
        )
    result = summarize(raw, rows, blind)
    require(result == read(folder / "results.json"), "reconstruction differs")
    return result, rows
