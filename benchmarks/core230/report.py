"""Generate an offline reader from public evidence without contacting a model."""

import json
from .score import ARMS, HERE, dataset, index, load, read, score


def pack():
    tasks, key = dataset()
    rows = index(load(HERE / "predictions.jsonl"), key)
    overlap = set(read("overlap.json"))
    entries = []
    for t in tasks:
        i = t["id"]
        decisions = {}
        for arm in ARMS:
            r = rows[i, arm]
            decisions[arm] = dict(
                answer=r["answer"],
                route=r["route"],
                observation=r["observation"],
                draft=r["draft"],
                feedback=r["feedback"],
                calls=[
                    [c["stage"], c["raw"], c["input_tokens"], c["output_tokens"]]
                    for c in r["calls"]
                ],
            )
        entries.append(dict(**t, **key[i], overlap=i in overlap, decisions=decisions))
    return dict(rows=entries, stats=score(), diagnostic=read("diagnostic.json"))


def render(payload):
    data = json.dumps(
        payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    ).replace("<", "\\u003c")
    return (HERE / "reader.html").read_text().replace("__BENCHMARK_DATA__", data)


if __name__ == "__main__":
    print(render(pack()))
