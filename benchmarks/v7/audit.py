"""Offline publication audit. Use --replay to execute each policy again."""

import argparse
from skillgraph import study_v7 as scoring
from skillgraph.bench_v6 import digest
from skillgraph.study import ledger, read, require
from .publish import HERE
from .trial import lock


def audit(replay):
    raw = ledger(HERE / "calls.jsonl")
    manifest = read(HERE / "manifest.json")
    freeze = read(HERE / "freeze.json")
    require(
        digest(freeze) == manifest["freeze"] and freeze == lock(raw),
        "input or protocol drift",
    )
    result, rows = scoring.score(HERE, replay)
    require(digest(result) == manifest["results"], "score drift")
    print("Verified", len(raw), "calls and", len(rows), "rows, replay", replay)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--replay", action="store_true")
    audit(p.parse_args().replay)
