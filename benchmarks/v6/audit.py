"""Rebuild frozen packets and plans, including the recorded parser amendment."""

import json
from hashlib import sha256
from pathlib import Path
from skillgraph import study_v6 as study
from skillgraph.bench_v6 import digest
from skillgraph.study import ledger, read, require
from .trial import ROOT, lock

HERE = Path(__file__).parent
PARSER = "skillgraph/study_v6.py"


def verify(raw, freeze):
    current = lock(raw)
    data = (ROOT / PARSER).read_bytes()
    original = data.replace(
        b'order = answer["rank"].replace(" ", "")', b'order = answer["rank"]'
    )
    if current["files"][PARSER] != freeze["files"][PARSER]:
        require(original != data, "parser amendment missing")
        current["files"][PARSER] = sha256(original).hexdigest()
    require(current == freeze, "pre-run files or data differ")
    batches = [("tickets", "judge"), ("plan",), ("first",), ("second",)]
    end = 0
    for kinds in batches:
        group = [v for k, v in raw.items() if k.split("-")[0] in kinds]
        require(min(v["started_ns"] for v in group) > end, "out of order calls")
        end = max(v["ended_ns"] for v in group)


def spaces(raw):
    return [
        k
        for tag in sorted(raw)
        if tag.startswith("plan-")
        for k, r in json.loads(raw[tag]["raw_text"]).items()
        if " " in r["rank"]
    ]


def verify_actions(adapter, metrics, rows):
    fields = {"id", "phase", "arm", "first", "reads", "correct"}
    selected = [
        {k: v for k, v in r.items() if k not in fields}
        for r in rows
        if r["arm"] == "neocortex"
    ]
    require(
        adapter["actions_sha256"] == digest(selected),
        "host and portable decoder disagree",
    )
    require(
        adapter["snapshot"] == metrics["snapshots"]["neocortex"]["digest"],
        "memory snapshot differs",
    )


def main():
    raw = ledger(HERE / "calls.jsonl")
    verify(raw, read(HERE / "freeze.json"))
    metrics, rows = study.score(HERE)
    manifest = read(HERE / "manifest.json")
    require(manifest["spaces"] == spaces(raw), "format changes")
    require(
        manifest["parser"] == sha256((ROOT / PARSER).read_bytes()).hexdigest(),
        "parser changed",
    )
    adapter = read(HERE / "router.json")
    require(digest(adapter) == manifest["router"], "adapter log changed")
    verify_actions(adapter, metrics, rows)
    expected = [
        r["path"][0]
        for r in rows
        if r["arm"] == "neocortex" and r["id"] in adapter["queries"]
    ]
    require(
        expected == [a["choice"] for a in adapter["queries"].values()],
        "choice disagreement",
    )
    print(
        f"Verified {metrics['calls']} calls, {len(rows)} paired rows and {len(expected)} decoder choices"
    )


if __name__ == "__main__":
    main()
