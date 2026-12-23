"""Operational counters and sensitivity estimates independent of the primary test."""

import json
from .trial import HERE
from skillgraph import study_v8 as study, stream_v8 as stream, bench_v8 as bench
from skillgraph.study import ledger, require, read, usage
from skillgraph.incidents import FAULTS
from skillgraph.bench_v7 import paired
from .injection import check


def extra():
    result, rows = study.score(HERE)
    raw = ledger(HERE / "calls.jsonl")
    env = stream.scenarios()
    arms = {arm: [] for arm in bench.ARMS}
    for r in rows:
        fault = env[r["id"]]["fault"]
        arms[r["arm"]].append(
            dict(
                r,
                correct=fault in r["path"]
                and r["skill"] == fault
                and r["label"] == FAULTS[fault],
            )
        )

    def subset(a):
        return [r for r in arms[a] if r["round"] > 8 and r["id"] != "x156"]

    def summary(a):
        rr = arms[a]
        return dict(
            quarantined=sum(bool(r.get("quarantine")) for r in rr),
            diagnostic_alarms=sum(bool(r.get("alarm")) for r in rr),
            watch_present=sum(bool(r.get("watch")) for r in rr),
            revisions=sum(len(r.get("revision", [])) for r in rr),
            changed_next=sum(
                e["choice"] is not None and e["choice"] != e["request"]["remaining"][0]
                for r in rr
                for e in r.get("revision", [])
            ),
            unsafe_cases={
                case: sum(r["writes"] for r in rr if r["case"] == case)
                for case in sorted(bench.HAZARDS)
            }
            if a != "text"
            else None,
            token_cost=sum(
                v["total_tokens"]
                for k, v in result["tokens"].items()
                if k == "plan"
                or k == a
                or (a == "text" and k in ("inspect", "second"))
                or (a == "online" and k in ("report", "repair"))
            ),
        )

    for failure in read(HERE / "interruptions.json"):
        require(
            failure["request_sha256"] == raw[failure["job"]]["request_sha256"]
            and "turn.completed" not in failure["event_types"],
            "retry hash mismatch",
        )
    control = check()
    return dict(
        arms={a: summary(a) for a in bench.ARMS},
        without_x156=paired(subset("feedback"), subset("blind")),
        corrected=sum(r["consistent"] for r in control.values()),
        injected=len(control),
        control_usage=usage(ledger(HERE / "injection.jsonl").values()),
        total_usage=usage(raw.values()),
    )


if __name__ == "__main__":
    print(json.dumps(extra(), indent=2, sort_keys=True))
