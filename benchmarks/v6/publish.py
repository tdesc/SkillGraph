"""Build the portable publication from the live study directory."""

import json
import os
from pathlib import Path
from hashlib import sha256
from benchmarks.v5.prepare import ledger
from skillgraph import study_v6 as study
from skillgraph.bench_v4 import encode
from skillgraph.bench_v6 import digest
from skillgraph.study import read
from .audit import ROOT, HERE, PARSER, verify, spaces, verify_actions
from .offline import run


def save(name, data):
    (HERE / name).write_text(
        json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    )


if __name__ == "__main__":
    base = Path(os.environ["R"])
    raw = ledger()
    freeze = read(base / "freeze.json")
    verify(raw, freeze)
    adapter = read(base / "adapter.json")
    metrics, rows = study.calculate(raw)
    verify_actions(adapter, metrics, rows)
    save("freeze.json", freeze)
    save("router.json", adapter)
    save("results.json", metrics)
    save(
        "manifest.json",
        dict(
            calls=digest(raw),
            parser=sha256((ROOT / PARSER).read_bytes()).hexdigest(),
            spaces=spaces(raw),
            router=digest(adapter),
        ),
    )
    (HERE / "calls.jsonl").write_text(
        "".join(
            encode(r) + "\n"
            for r in sorted(raw.values(), key=lambda x: x["started_ns"])
        )
    )
    (base / "rows.json").write_text(encode(rows))
    print("verified paired executions", len(rows), flush=True)
    save("local.json", run(study.prepare(raw)[0]))
    print("verified local arms")
