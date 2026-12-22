"""Freeze the design before solver calls, then evaluate in separate arm processes."""

from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path
import json
import os
from skillgraph import stream_v7 as stream, bench_v7 as bench
from skillgraph.bench_v6 import digest
from skillgraph.bench_v4 import encode
from skillgraph.study import require, read
from benchmarks.v5.prepare import ledger
from benchmarks.v5.collect import submit

ROOT = Path(__file__).resolve().parents[2]


def lock(raw):
    questions, _ = stream.tickets(raw)
    prep = {}
    for tag, model, packet in stream.preparation(raw):
        require(
            raw[tag]["requested_model"] == model
            and raw[tag]["request_sha256"] == digest(packet),
            "changed preparation",
        )
        prep[tag] = digest(raw[tag])
    names = ["benchmarks/v7/" + n for n in ("PLAN.md", "trial.py", "prepare.py")] + [
        "skillgraph/" + n + ".py"
        for n in (
            "engineering",
            "v4",
            "v5",
            "v6",
            "v7",
            "incidents",
            "bench_v6",
            "bench_v7",
            "stream_v7",
            "study_v6",
            "study_v7",
        )
    ]
    return dict(
        files={n: sha256((ROOT / n).read_bytes()).hexdigest() for n in names},
        preparation=prep,
        environment=digest(stream.scenarios()),
        tickets=digest(questions),
    )


def worker(arm, tasks, plans):
    return list(bench.rows_for(arm, bench.evaluate_cell(arm, tasks, plans)))


def run():
    base = Path(os.environ["R"])
    frozen = lock(ledger())
    path = base / "freeze.json"
    if not path.exists():
        path.write_text(json.dumps(frozen, sort_keys=True, indent=2) + "\n")
    require(read(path) == frozen, "study changed")
    submit(list(stream.schedule(ledger(), "plan")))
    raw = ledger()
    tasks, _ = stream.tickets(raw)
    plans = stream.plans(raw)
    with ProcessPoolExecutor(max_workers=2) as pool:
        jobs = {a: pool.submit(worker, a, tasks, plans) for a in bench.GRAPHS}
        for stage in ("first", "second"):
            submit(list(stream.schedule(ledger(), stage)))
        rows = list(bench.rows_for("text", stream.answers(ledger(), plans)))
        for job in jobs.values():
            rows.extend(job.result())
    require(lock(ledger()) == frozen, "protocol drift")
    (base / "rows.jsonl").write_text("".join(encode(r) + "\n" for r in rows))


if __name__ == "__main__":
    run()
