"""Offline publication and optional private verification."""

import argparse
import csv
import os
from pathlib import Path
import json
from .trial import HERE, freeze, run
from benchmarks.transfer import inventory
from skillgraph import study_v11
from skillgraph.bench_v6 import digest
from skillgraph.study import read, require


def audit(private=False):
    pin = read(HERE / "manifest.json")
    require(pin["files"] == freeze(), "source drift")
    result, rows = study_v11.score(HERE, True)
    if private:
        folder = Path(os.environ["R"])
        tasks = read(folder / "cases.json")
        require(pin["inputs"] == digest(tasks), "input drift")
        for t in tasks:
            require(
                inventory.local(Path(os.environ["C"]), t["sha"]) == t["local"],
                "Git changed",
            )
            require(
                inventory.remote(read(folder / t["pr"])) == t["remote"],
                "reference changed",
            )
        study, ledger = run(folder, False)
        require(
            ledger == pin["ledger"] and digest(study) == pin["study"], "receipt drift"
        )
    print(
        len(rows), "decisions,", result["total"]["calls"], "calls, runtime", pin["base"]
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--private", action="store_true")
    p.add_argument("--export", action="store_true")
    args = p.parse_args()
    if args.export:
        result, rows = study_v11.evaluate(read(HERE / "study.json"))
        (HERE / "results.json").write_text(
            json.dumps(result, indent=2, sort_keys=True) + "\n"
        )
        with (HERE / "comparison.csv").open("w", newline="") as file:
            table = csv.writer(file, lineterminator="\n")
            keys = [k for k in result["all"]["full"] if k != "final_profiles"]
            table.writerow(["sample", "mode", *keys])
            for sample in ("holdout", "all"):
                for mode, metrics in result[sample].items():
                    table.writerow([sample, mode, *(metrics[k] for k in keys)])
        with (HERE / "episodes.csv").open("w", newline="") as file:
            table = csv.writer(file, lineterminator="\n")
            keys = [k for k in rows[0] if k != "trace"]
            table.writerow([*keys, "profiles", "choices"])
            for row in rows:
                trace = row["trace"]
                table.writerow(
                    [
                        *(row[k] for k in keys),
                        " ".join(s["profile"] for s in trace),
                        " ".join(s["choice"] for s in trace),
                    ]
                )
    audit(args.private)
