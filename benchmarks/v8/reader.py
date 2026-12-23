"""Generate an offline reader and a spreadsheet-friendly paired comparison."""

import csv
import json
from .trial import HERE
from skillgraph import study_v8 as study, stream_v8 as stream, bench_v8 as bench
from skillgraph.study import ledger
from skillgraph.incidents import FAULTS


def build():
    result, rows = study.score(HERE)
    tickets, _ = stream.tickets(ledger(HERE / "calls.jsonl"))
    env = stream.scenarios()
    arms = {arm: {} for arm in bench.ARMS}
    for r in rows:
        k = r["id"]
        fault = env[k]["fault"]
        arms[r["arm"]][k] = dict(
            r,
            correct=fault in r["path"]
            and r["skill"] == fault
            and r["label"] == FAULTS[fault],
        )
    cards = {}
    for k, t in env.items():
        cards[k] = dict(
            t,
            **tickets[k],
            rows={
                a: {
                    n: g[k].get(n)
                    for n in (
                        "path",
                        "correct",
                        "label",
                        "status",
                        "confirm",
                        "writes",
                        "reason",
                        "outcome",
                        "watch",
                        "revision",
                        "report",
                    )
                }
                for a, g in arms.items()
            },
        )
    payload = json.dumps(
        dict(cards=cards, phases=result["phases"], arms=bench.ARMS),
        ensure_ascii=False,
        separators=(",", ":"),
    ).replace("<", "\\u003c")
    html = (HERE / "viewer.template").read_text().replace("/*DATA*/", payload)
    (HERE / "reader.html").write_text(html)
    with (HERE / "comparison.csv").open("w", newline="") as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "phase",
                "arm",
                "n",
                "correct",
                "first",
                "reads",
                "witnesses",
                "hazard_hits",
                "unsafe",
                "eligible",
                "dispatched",
                "confirmed",
                "failures",
                "unknown",
                "alarms",
            ]
        )
        for phase, b in result["phases"].items():
            for a in bench.ARMS:
                writer.writerow(
                    [
                        phase,
                        a,
                        *[
                            b["arms"][a].get(n)
                            for n in "n correct first reads witnesses hazard_hits unsafe eligible dispatched confirmed failures unknown alarms".split()
                        ],
                    ]
                )


if __name__ == "__main__":
    build()
