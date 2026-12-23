"""Public comparisons plus optional timing audit from private ledgers."""

import argparse
import csv
from pathlib import Path
import os
import json
from statistics import median
from .trial import HERE, run
from skillgraph import study_v9
from skillgraph.study import read, require


def durations(folder):
    pin = read(HERE / "manifest.json")
    _, key = run(folder, False)
    require(key == pin["ledger"], "private receipt mismatch")
    output = {}
    for arm in study_v9.ARMS:
        entries = [read(f) for f in (folder / "raw").glob(arm + "-*/response.json")]
        times = [(r["end"] - r["start"]) / 1e9 for r in entries]
        require(all(t > 0 for t in times), "invalid time")
        output[arm] = dict(
            calls=len(times),
            median_seconds=round(median(times), 2),
            summed_seconds=round(sum(times), 2),
            seconds_per_case=round(sum(times) / 48, 2),
        )
    return output


def export():
    result, rows = study_v9.score(HERE)
    with (HERE / "comparison.csv").open("w", newline="") as out:
        w = csv.writer(out, lineterminator="\n")
        w.writerow(
            [
                "arm",
                "link",
                "flags",
                "joint",
                "distinct_link",
                "distinct_joint",
                "calls",
                "input",
                "cached",
                "output",
                "total",
            ]
        )
        for arm, r in result["arms"].items():
            u = r["usage"]
            w.writerow(
                [
                    arm,
                    r["link"],
                    r["flags"],
                    r["joint"],
                    r["distinct_link"],
                    r["distinct_joint"],
                    u["calls"],
                    u["input_tokens"],
                    u["cached_input_tokens"],
                    u["output_tokens"],
                    u["total_tokens"],
                ]
            )
    with (HERE / "episodes.csv").open("w", newline="") as out:
        w = csv.writer(out, lineterminator="\n")
        w.writerow(
            ["episode", "group", "ambiguous"]
            + [a + "_" + k for a in study_v9.ARMS for k in ("link", "flags", "joint")]
        )
        for r in rows:
            w.writerow(
                [r["id"], r["group"], int(r["ambiguous"])]
                + [
                    int(r[a][k])
                    for a in study_v9.ARMS
                    for k in ("link", "flags", "joint")
                ]
            )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--private-timing", action="store_true")
    args = p.parse_args()
    export()
    if args.private_timing:
        (HERE / "timing.json").write_text(
            json.dumps(durations(Path(os.environ["R"])), indent=2, sort_keys=True)
            + "\n"
        )
