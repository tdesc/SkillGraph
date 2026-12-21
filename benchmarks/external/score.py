"""Recompute the paired summary without Docker, network or model access."""

import json
from pathlib import Path
from statistics import mean

HERE = Path(__file__).parent
ARMS = ("none", "text", "v2", "v3")


def summarize(plan, reports):
    if set(plan["tasks"]) != set(reports) or not reports:
        raise ValueError("Missing or unexpected task")
    scores = {arm: [] for arm in ARMS}
    events = set()
    models = set()
    for name, order in plan["tasks"].items():
        report = reports[name]
        ref = report["control"]
        if (
            ref["task"] != name
            or ref["arm"] != "oracle"
            or ref["exit"] != 0
            or ref["reward"] != 1
            or ref["tests"] <= 0
            or ref["passed"] != ref["tests"]
        ):
            raise ValueError("Invalid reference")
        empty = report["empty"]
        if (
            empty["reward"] != 0
            or empty["task"] != name
            or empty["image"] != ref["image"]
            or empty["tests"] != ref["tests"]
        ):
            raise ValueError("Invalid negative control")
        rows = report["rows"]
        if sorted(order) != sorted(ARMS) or [r["arm"] for r in rows] != order:
            raise ValueError("Unpaired task")
        for r in rows:
            if (
                r["task"] != name
                or r["image"] != ref["image"]
                or r["tests"] != ref["tests"]
            ):
                raise ValueError("Different execution conditions")
            if not (0 <= r["reward"] <= 1 and 0 <= r["passed"] <= r["tests"]):
                raise ValueError("Invalid score")
            models.add(r["model"])
            if "gateway" in r:
                event = r["gateway"]["ts"]
                if event in events:
                    raise ValueError("Duplicate gateway receipt")
                events.add(event)
            scores[r["arm"]].append(r["reward"])
    if len(models) != 1:
        raise ValueError("Different models")
    return {
        arm: {"rewards": values, "mean": mean(values)} for arm, values in scores.items()
    }


if __name__ == "__main__":
    plan = json.loads((HERE / "plan.json").read_text())
    reports = json.loads((HERE / "results.json").read_text())
    print(json.dumps(summarize(plan, reports), indent=2))
