"""Pack only complete host calls in frozen order, without reading any label key."""

import argparse
import json
from hashlib import sha256
from pathlib import Path
from skillgraph import study
from .trial import jobs


def collect(source, destination):
    trials = {tag: (model, group, arm, raw) for tag, model, group, arm, raw in jobs()}
    observed = {p.parent.name for p in source.glob("*/decision.json")}
    study.require(observed == set(trials), "expected a complete set of fresh calls")
    records = []
    for tag, (model, group, arm, raw) in trials.items():
        row = study.read(source / tag / "decision.json")
        study.require(
            row["job"] == tag and row["request_sha256"] == sha256(raw).hexdigest(),
            "frozen request mismatch",
        )
        study.check_batch(row, model, group, arm, json.loads(raw))
        records.append(study.encode(row))
    content = "\n".join(records) + "\n"
    with destination.open("x", encoding="utf-8") as out:
        out.write(content)
    return dict(calls=len(records), sha256=sha256(content.encode()).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    print(collect(args.source, args.destination))
