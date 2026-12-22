"""Generate an offline reader from a complete, verified ledger."""

import json
from skillgraph import study
from .trial import HERE


def pack():
    report, details = study.score(HERE)
    key = study.keys(HERE)
    cards = {}
    for suite, group, arms, items in study.batches(HERE):
        for t in items:
            cards[t["id"]] = dict(**t, suite=suite, reference=key[t["id"]], rows={})
    for row in details:
        cards[row["id"]]["rows"].setdefault(row["model"], {})[row["arm"]] = {
            name: row[name]
            for name in ("choice", "status", "labels", "unanswered", "correct")
        }
    return dict(
        report=report, cards=list(cards.values()), audit=study.read(HERE / "audit.json")
    )


def render(payload):
    data = json.dumps(
        payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    )
    return (
        (HERE / "reader.html")
        .read_text(encoding="utf-8")
        .replace("__STUDY__", data.replace("<", "\\u003c"))
    )


if __name__ == "__main__":
    print(render(pack()))
