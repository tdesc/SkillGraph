"""One portable HTML file with 360 tickets and all 13 paired decisions."""

import json
from .publish import HERE
from skillgraph import bench_v7 as bench, stream_v7 as stream, study_v7
from skillgraph.study import ledger

if __name__ == "__main__":
    metrics, rows = study_v7.score(HERE)
    tickets, _ = stream.tickets(ledger(HERE / "calls.jsonl"))
    arms = [
        "111",
        "v6_online",
        "v6_frozen",
        "v7_frozen",
        "cold",
        "text",
        *[a for a in bench.CELLS if a != "111"],
    ]
    index = {(r["id"], r["arm"]): r for r in rows}
    names = list(stream.MENU)
    cases = []
    for k, t in stream.scenarios().items():
        cells = []
        for a in arms:
            r = index[k, a]
            cells.append(
                [
                    int(r["correct"]),
                    [names.index(n) for n in r["path"]],
                    r.get("expert"),
                    int(r.get("alarm", False)),
                    r.get("pressure"),
                    r.get("quarantine"),
                    r.get("status"),
                ]
            )
        cases.append(
            dict(
                id=k,
                site=t["site"],
                kind=t["kind"],
                round=t["round"],
                ticket=tickets[k],
                fault=names.index(t["fault"]),
                cells=cells,
            )
        )
    data = dict(cases=cases, arms=arms, names=names, results=metrics["phases"])
    packet = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace(
        "<", "\\u003c"
    )
    (HERE / "reader.html").write_text(
        (HERE / "viewer.template").read_text().replace("/*DATA*/", packet)
    )
