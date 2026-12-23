"""Offline publication and optional private verification."""

import argparse
import os
from pathlib import Path
import json
from .trial import HERE, freeze, run
from benchmarks.transfer import inventory
from skillgraph import study_v9
from skillgraph.bench_v6 import digest
from skillgraph.study import read, require


def audit(private=False):
    pin = read(HERE / "manifest.json")
    require(pin["files"] == freeze(), "source drift")
    result, rows = study_v9.score(HERE, True)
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
    print(len(rows), "cases,", result["total"]["calls"], "calls, runtime", pin["base"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--private", action="store_true")
    p.add_argument("--export", action="store_true")
    args = p.parse_args()
    if args.export:
        result, _ = study_v9.evaluate(read(HERE / "study.json"))
        (HERE / "results.json").write_text(
            json.dumps(result, indent=2, sort_keys=True) + "\n"
        )
    audit(args.private)
