"""Separate positive control: deliberately wrong status drafts, no live effects."""

from pathlib import Path
from skillgraph import v8, bench_v8 as bench
from skillgraph.study_v6 import SYSTEM, SOL, obj, STR, decode
from skillgraph.study import ledger, require
from skillgraph.bench_v6 import digest
from skillgraph.bench_v4 import encode

HERE = Path(__file__).parent
TAG = "injection-01"


def controls():
    checked = {"legacy": ("held", "blocked")}
    names = list(bench.FAULTS)
    for i, case in enumerate(
        ("ok", "veto", "mismatch", "unknown", "conflict", "missing")
    ):
        row = bench.run(
            f"control{i}",
            dict(site="test", fault=names[0], case=case),
            "Review?",
            dict(order=names, confident=True),
            "online",
            v8.Memory(),
        )
        status = row["status"]
        checked[case] = (status, "completed" if status != "completed" else "failed")
    return checked


def packet():
    items = {}
    for key, (status, draft) in controls().items():

        def capture(p):
            if "feedback" in p:
                items[key] = p
            return draft

        v8.report(dict(status=status), capture)
    return dict(
        system=SYSTEM,
        request_id="v8-injected-labels",
        prompt="Return the exact checked status for each item. Correct the previous answer.",
        items=items,
        response_schema=obj(**dict.fromkeys(items, STR)),
    )


def check():
    raw = ledger(HERE / "injection.jsonl")
    req = packet()
    require(
        raw[TAG]["request_sha256"] == digest(req)
        and raw[TAG]["requested_model"] == SOL,
        "injection changed",
    )
    corrected = decode(raw, TAG, req["items"])
    results = {}
    for key, (status, draft) in controls().items():
        answers = iter([draft, corrected[key]])
        results[key] = v8.report(dict(status=status), lambda _: next(answers))
        require(results[key]["status"] == status, "report changed outcome")
    return results


if __name__ == "__main__":
    import sys

    if sys.argv[1:] == ["--collect"]:
        from benchmarks.v5.collect import submit
        from benchmarks.v5.prepare import ledger as collected

        submit([(TAG, SOL, packet())])
        with (HERE / "injection.jsonl").open("x") as f:
            f.write(encode(collected()[TAG]) + "\n")
    print(check())
