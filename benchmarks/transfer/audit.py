"""Offline publication check. Private audit is explicit and never calls a model."""

import argparse
import os
from pathlib import Path
from . import trial, inventory
from skillgraph.transfer_analysis import score
from skillgraph.bench_v6 import digest
from skillgraph.study import read, require


def audit(replay=False, private=False):
    root = trial.HERE
    pin = read(root / "manifest.json")
    require(pin["files"] == trial.freeze(), "frozen source drift")
    result, rows = score(root, replay)
    if private:
        folder = Path(os.environ["R"])
        source = inventory.read(Path(os.environ["C"]), folder)
        require(
            digest(source) == pin["input"] == digest(read(folder / "input.json")),
            "private input drift",
        )
        study, ledger = trial.collect(folder, False)
        require(
            ledger == pin["ledger"] and digest(study) == pin["study"],
            "private receipt mismatch",
        )
    print(
        len(rows),
        "changes,",
        result["usage"]["total"]["calls"],
        "calls, runtime",
        pin["base"],
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--private", action="store_true")
    p.add_argument("--replay", action="store_true")
    args = p.parse_args()
    audit(args.replay, args.private)
