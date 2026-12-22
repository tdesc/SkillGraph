"""Publish only the compact model receipts and normalized study evidence."""

from pathlib import Path
import json
import os
from benchmarks.v5.prepare import ledger
from skillgraph import study_v7 as scoring
from skillgraph.bench_v6 import digest
from skillgraph.bench_v4 import encode
from skillgraph.study import read, require
from .trial import lock

HERE = Path(__file__).parent


def save(name, data):
    (HERE / name).write_text(
        json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    )


if __name__ == "__main__":
    base = Path(os.environ["R"])
    raw = ledger()
    freeze = read(base / "freeze.json")
    require(freeze == lock(raw), "protocol changed")
    _, blind = scoring.verify(raw, freeze)
    lines = (base / "rows.jsonl").read_text()
    rows = [json.loads(line) for line in lines.splitlines()]
    result = scoring.summarize(raw, rows, blind)
    save("freeze.json", freeze)
    save("results.json", result)
    save(
        "manifest.json",
        dict(calls=digest(raw), results=digest(result), freeze=digest(freeze)),
    )
    (HERE / "calls.jsonl").write_text(
        "".join(
            encode(r) + "\n"
            for r in sorted(raw.values(), key=lambda x: x["started_ns"])
        )
    )
    (HERE / "rows.jsonl").write_text(lines)
    print("Published", len(rows), "rows and", len(raw), "calls")
