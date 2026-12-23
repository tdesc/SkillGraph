"""Export only the benchmark ledger, normalized observations and protocol."""

import json
import os
from pathlib import Path
from benchmarks.v5.prepare import ledger
from .trial import HERE, lock
from skillgraph import study_v8 as study
from skillgraph.bench_v4 import encode
from skillgraph.bench_v6 import digest
from skillgraph.study import read, require


def save(name, value):
    (HERE / name).write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def main():
    scratch = Path(os.environ["R"])
    raw = ledger()
    frozen = read(scratch / "freeze.json")
    runtime = read(scratch / "runtime.json")
    require(frozen == lock(raw), "lock mismatch")
    require(runtime["source"] == digest(frozen["files"]), "runtime drift")
    rows = (scratch / "rows.jsonl").read_text()
    result = study.analyze([json.loads(r) for r in rows.splitlines()], raw)
    calls = sorted(raw.values(), key=lambda r: r["started_ns"])
    (HERE / "calls.jsonl").write_text("".join(encode(r) + "\n" for r in calls))
    (HERE / "rows.jsonl").write_text(rows)
    interruptions = []
    for path in sorted(scratch.glob("failed-*/*/metadata.json")):
        info = read(path)
        key = path.parents[1].name.removeprefix("failed-").rsplit("-", 1)[0]
        require(
            info["status"] == "failed"
            and info["reason"] == "failed_turn"
            and "turn.completed" not in info["event_types"],
            "unexpected interruption",
        )
        interruptions.append(
            dict(
                job=key,
                **{
                    k: info[k]
                    for k in ("reason", "event_types", "request_sha256", "elapsed_s")
                },
            )
        )
    save("interruptions.json", interruptions)
    save("freeze.json", frozen)
    save("preflight.json", read(scratch / "preflight.json"))
    save("results.json", result)
    save(
        "manifest.json",
        dict(
            calls=digest(raw),
            results=digest(result),
            freeze=digest(frozen),
            runtime=runtime,
        ),
    )


if __name__ == "__main__":
    main()
