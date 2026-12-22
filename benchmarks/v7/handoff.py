"""Rebuild 120 local training events, send no records or keys to the new process."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile

from skillgraph import stream_v7 as stream, v7
from skillgraph.bench_v6 import digest
from skillgraph.incidents import FAULTS, records
from skillgraph.study import ledger, require

HERE = Path(__file__).parent

# Receives a memory snapshot and (mission, proposal) pairs on stdin. Import
# only the routing API. Run from an empty directory with an explicit package.
CHILD = """
import sys,json
sys.path.insert(0,sys.argv[1])
from skillgraph import v7
payload=json.load(sys.stdin)
memory=v7.Memory.model_validate(payload["memory"])
assert memory.frozen
selected={}
for mission,proposal in payload["cases"]:
    choose=lambda p:proposal
    selected[mission["episode"]]=[
        v7.preview(mission,choose,memory=memory)["selected"],
        v7.preview(mission,choose)["selected"]]
json.dump(selected,sys.stdout)
"""


def packet(raw):
    questions, _ = stream.tickets(raw)
    plans = stream.plans(raw)
    memory = v7.Memory()
    cases = []
    for k, t in stream.scenarios().items():
        mission = dict(
            version=7,
            episode=k,
            context=t["site"],
            question=questions[k],
            probes={n: [x] for n, x in FAULTS.items()},
            budget=2,
        )
        if t["round"] <= 10:
            evidence = records(k, t["fault"])

            def reader(name):
                return dict(record=evidence[name], referral=t["links"].get(name))

            v7.execute(mission, lambda _: plans[k], reader, memory=memory, learn=True)
        else:
            cases.append([mission, plans[k]])
    return dict(memory=memory.freeze().model_dump(), cases=cases)


def restart(raw):
    payload = packet(raw)
    root = Path(v7.__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory() as folder:
        result = subprocess.run(
            [sys.executable, "-I", "-c", CHILD, str(root)],
            cwd=folder,
            input=json.dumps(payload),
            text=True,
            capture_output=True,
            check=True,
            timeout=60,
        )
    return payload, json.loads(result.stdout)


def verify(raw, rows):
    payload, decisions = restart(raw)
    expected = {(r["id"], r["arm"]): r["path"][0] for r in rows if r["round"] > 10}
    require(len(decisions) == 240, "missing previews")
    require(
        all(
            pair == [expected[k, "v7_frozen"], expected[k, "cold"]]
            for k, pair in decisions.items()
        ),
        "restart mismatch",
    )
    return dict(
        training=len(payload["memory"]["seen"]),
        new_cases=len(decisions),
        changes=sum(w != c for w, c in decisions.values()),
        input_sha256=digest(payload),
        choices_sha256=digest(decisions),
    )


if __name__ == "__main__":
    raw = ledger(HERE / "calls.jsonl")
    rows = [json.loads(line) for line in (HERE / "rows.jsonl").read_text().splitlines()]
    print(json.dumps(verify(raw, rows), indent=2))
