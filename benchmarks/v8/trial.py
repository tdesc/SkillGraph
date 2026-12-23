"""Role-separated fresh collection. Freeze before any measured solver call."""

from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
from benchmarks.v5.collect import submit
from benchmarks.v5.prepare import ledger
from skillgraph import stream_v8 as stream, study_v8 as study, v8
from skillgraph.bench_v4 import encode
from skillgraph.bench_v6 import digest
from skillgraph.study import read, require

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).parent


def lock(raw):
    questions, _ = stream.tickets(raw)
    prep = {}
    for tag, model, packet in [*stream.prepare(), *stream.repairs(raw)]:
        require(
            raw[tag]["requested_model"] == model
            and raw[tag]["request_sha256"] == digest(packet),
            "preparation changed",
        )
        prep[tag] = digest(raw[tag])
    names = ["benchmarks/v8/" + n for n in ("PLAN.md", "trial.py", "prepare.py")] + [
        "skillgraph/" + n + ".py"
        for n in (
            "v4",
            "v5",
            "v6",
            "v7",
            "v8",
            "engineering",
            "incidents",
            "study_v6",
            "bench_v6",
            "bench_v7",
            "stream_v8",
            "trial_v8",
            "bench_v8",
            "study_v8",
            "packets_v8",
            "evidence_v8",
        )
    ]
    return dict(
        preparation=prep,
        environment=digest(stream.scenarios()),
        questions=digest(questions),
        files={n: sha256((ROOT / n).read_bytes()).hexdigest() for n in names},
    )


def main():
    scratch = Path(os.environ["R"])
    frozen = lock(ledger())
    path = scratch / "freeze.json"
    if not path.exists():
        path.write_text(json.dumps(frozen, indent=2, sort_keys=True) + "\n")
    require(read(path) == frozen, "protocol drift")
    require(
        Path(v8.__file__).resolve() == ROOT / "skillgraph/v8.py",
        "wrong runtime checkout",
    )
    revision = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], text=True, cwd=ROOT
    ).strip()
    print(
        "Runtime base",
        revision,
        "source",
        frozen["files"]["skillgraph/v8.py"],
        flush=True,
    )

    def exchange(jobs):
        submit(jobs)
        return ledger()

    rows = study.run(ledger(), exchange)
    require(frozen == lock(ledger()), "code changed during trial")
    (scratch / "rows.jsonl").write_text("".join(encode(r) + "\n" for r in rows))
    (scratch / "runtime.json").write_text(
        encode(dict(base=revision, source=digest(frozen["files"]))) + "\n"
    )


if __name__ == "__main__":
    main()
