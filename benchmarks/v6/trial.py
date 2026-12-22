"""Live, staged calls. The paired arms share one fresh semantic proposal per case."""

from pathlib import Path
from hashlib import sha256
import os
import json
from benchmarks.v5.collect import submit
from benchmarks.v5.prepare import ledger
from skillgraph import study_v6 as study
from skillgraph.bench_v6 import digest
from skillgraph.incidents import scenarios
from .prepare import jobs

ROOT = Path(__file__).resolve().parents[2]


def lock(raw):
    tasks, _ = study.prepare(raw)
    prep = {}
    for tag, model, packet in jobs():
        if (
            raw[tag]["request_sha256"] != digest(packet)
            or raw[tag]["requested_model"] != model
        ):
            raise ValueError("preparation packet changed")
        prep[tag] = digest(raw[tag])
    names = ["benchmarks/v6/" + p for p in ("PLAN.md", "prepare.py", "trial.py")] + [
        "skillgraph/" + p + ".py"
        for p in (
            "v4",
            "v5",
            "v6",
            "neocortex",
            "incidents",
            "study_v6",
            "bench_v6",
            "engineering",
        )
    ]
    return dict(
        files={n: sha256((ROOT / n).read_bytes()).hexdigest() for n in names},
        preparation=prep,
        environment=digest(scenarios()),
        tickets=digest(tasks),
    )


def main():
    frozen = lock(ledger())
    path = Path(os.environ["R"]) / "freeze.json"
    if not path.exists():
        path.write_text(json.dumps(frozen, indent=2, sort_keys=True) + "\n")
    if json.loads(path.read_bytes()) != frozen:
        raise ValueError("different protocol")
    for stage in ("plan", "first", "second"):
        submit(list(study.schedule(ledger(), stage)))


if __name__ == "__main__":
    main()
