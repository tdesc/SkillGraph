"""Supplementary fully local comparison, no Sol proposals or text verdicts."""

import json
from pathlib import Path
from skillgraph import local_planner, v4, v6
from skillgraph import bench_v6 as b
from skillgraph.study_v6 import prepare
from skillgraph.study import ledger

HERE = Path(__file__).parent


def run(tickets):
    rows = []
    for arm in ("dynamic", "portable"):
        memory = v6.Memory() if arm == "portable" else None
        for k, t in b.scenarios().items():
            if memory and t["phase"] != "train" and not memory.frozen:
                memory = memory.freeze()
            plan = local_planner.propose(
                dict(question=tickets[k], menu=v4.menu(b.MENU))
            )
            r = b.run(k, t, tickets[k], plan, memory, arm, None)
            rows.append(
                dict(
                    id=k,
                    phase=t["phase"],
                    arm=arm,
                    first=r["path"][0] == t["fault"],
                    correct=r["skill"] == t["fault"]
                    and r["label"] == b.FAULTS[t["fault"]],
                    **r,
                )
            )
    return rows


if __name__ == "__main__":
    tickets, _ = prepare(ledger(HERE / "calls.jsonl"))
    rows = run(tickets)
    if json.loads((HERE / "local.json").read_bytes()) != rows:
        raise ValueError("local results changed")
    print("verified 400 local executions")
