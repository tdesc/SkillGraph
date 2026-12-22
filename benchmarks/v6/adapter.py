"""Run the optional host-owned decoder on fresh proposals, with no text results."""

import json
from pathlib import Path
import os
from skillgraph import study_v6 as study
from skillgraph import bench_v6 as bench
from skillgraph import neocortex, v6
from benchmarks.v5.prepare import ledger


def run(raw, router):
    tickets, _ = study.prepare(raw)
    env = study.scenarios()
    history = v6.Memory()
    choices = {}
    rows = []
    for j, g in study.batches(env):
        plans = study.decode(raw, f"plan-{j:02}", g)
        for k, t in g.items():
            if t["phase"] != "train" and not history.frozen:
                history = history.freeze()
                frozen = bench.digest(history.model_dump())
            start = len(router.receipts)
            rows.append(
                bench.run(
                    k,
                    t,
                    tickets[k],
                    study.ranking(plans[k]),
                    history,
                    "neocortex",
                    router,
                )
            )
            if len(router.receipts) > start:
                choices[k] = router.receipts[-1]
    if bench.digest(history.model_dump()) != frozen:
        raise ValueError("held-out feedback leaked")
    return dict(
        source_sha256=router.source_sha256,
        queries=choices,
        snapshot=frozen,
        actions_sha256=bench.digest(rows),
    )


if __name__ == "__main__":
    report = run(ledger(), neocortex.Router())
    path = Path(os.environ["R"]) / "adapter.json"
    with path.open("x") as f:
        json.dump(report, f, indent=2)
    print("Neocortex predictions", len(report["queries"]))
