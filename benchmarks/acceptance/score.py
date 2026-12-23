import json
from pathlib import Path
from skillgraph.acceptance import run, NLA
from skillgraph.study import require, usage


def score():
    data = json.loads(Path(__file__).with_name("study.json").read_text())
    rows = data["rows"]
    require(len(rows) == 96, "cases")
    index = {}
    for arm in ("text", "hybrid"):
        index[arm] = {}
        for c in data["calls"]:
            if c["arm"] == arm:
                require(not index[arm].keys() & c["answers"].keys(), "duplicate")
                index[arm].update(c["answers"])
        require(set(index[arm]) == {f"q{i}" for i in range(96)}, "missing")
    for mode in ("digest_only", "script", "text", "graph", "hybrid"):
        fp = fn = holds = 0
        for i, (label, r) in enumerate(rows):
            if mode in ("script", "digest_only"):
                ok = r["delivered"] and r["expected"] == r["received"]
                if mode == "script":
                    ok = ok and r["revision"] == r["review"]
            elif mode == "text":
                ok = index[mode][f"q{i}"] == "ready"
            else:
                ok = (
                    run(
                        NLA,
                        r,
                        veto=mode == "hybrid" and index[mode][f"q{i}"] != "ready",
                    )["verdict"]
                    == "ready"
                )
            fp += ok and label != "actual"
            fn += not ok and label == "actual"
            holds += not ok
        print(
            mode,
            fp,
            fn,
            holds,
            usage(c for c in data["calls"] if c["arm"] == mode)["total_tokens"],
        )


if __name__ == "__main__":
    score()
