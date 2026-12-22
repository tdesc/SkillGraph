"""Generate an offline reader from the reconstructed paired rows."""

from pathlib import Path
import argparse
import json
from skillgraph import study_v6 as study
from skillgraph.bench_v6 import ARMS, digest
from skillgraph.study import ledger, read
from .audit import HERE

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("rows", type=Path, help="skillbench v6 --details JSONL")
    args = parser.parse_args()
    rows = [json.loads(line) for line in args.rows.read_text().splitlines()]
    if digest(rows) != read(HERE / "results.json")["rows_sha256"]:
        raise ValueError("use the published paired study")
    tickets, _ = study.prepare(ledger(HERE / "calls.jsonl"))
    arms = [*ARMS, "local_dynamic", "local_portable"]
    indexed = {(r["id"], r["arm"]): r for r in rows}
    indexed.update(
        {(r["id"], "local_" + r["arm"]): r for r in read(HERE / "local.json")}
    )
    data = []
    for k, t in study.scenarios().items():
        modes = []
        for a in arms:
            r = indexed[k, a]
            modes.append(
                [
                    int(r["correct"]),
                    [study.NAMES.index(n) for n in r["path"]],
                    r.get("status", ""),
                    int(r.get("override", False)),
                ]
            )
        data.append(
            [k, tickets[k], t["site"], t["phase"], study.NAMES.index(t["fault"]), modes]
        )
    doc = (HERE / "viewer.template").read_text()
    content = json.dumps(
        dict(items=data, names=study.NAMES), ensure_ascii=False, separators=(",", ":")
    ).replace("<", "\\u003c")
    (HERE / "reader.html").write_text(doc.replace("/*DATA*/", content))
