"""Independent offline checks against a source checkout, including the amendment."""

import argparse
from .trial import HERE, lock
from skillgraph import study_v8 as study
from skillgraph.bench_v6 import digest
from skillgraph.study import ledger, read, require


def audit(replay):
    raw = ledger(HERE / "calls.jsonl")
    frozen = read(HERE / "freeze.json")
    original = read(HERE / "preflight.json")
    require(lock(raw) == frozen, "source or input drift")
    require(dict(original, files=frozen["files"]) == frozen, "input changed")
    changes = {k for k, v in original["files"].items() if v != frozen["files"][k]}
    require(
        changes == {"benchmarks/v8/PLAN.md", "skillgraph/packets_v8.py"},
        "unexpected amendment",
    )
    manifest = read(HERE / "manifest.json")
    require(digest(frozen) == manifest["freeze"], "freeze changed")
    require(digest(frozen["files"]) == manifest["runtime"]["source"], "runtime changed")
    result, rows = study.score(HERE, replay)
    require(manifest["results"] == digest(result), "summary changed")
    print(len(raw), "calls,", len(rows), "rows, runtime", manifest["runtime"]["base"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--replay", action="store_true")
    audit(parser.parse_args().replay)
