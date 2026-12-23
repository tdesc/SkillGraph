"""Exploratory baselines and accounting. Never used to choose model actions."""

from itertools import combinations
from . import transfer
from .study import read, require


def accounting(usage):
    modes = ("plan", "text", "second", "revise", "audit")
    require(set(usage) == set(modes) | {"total"}, "unexpected usage stage")
    for field in (
        "calls",
        "input_tokens",
        "output_tokens",
        "total_tokens",
        "cached_input_tokens",
        "uncached_input",
    ):
        values = [usage[k][field] for k in modes]
        require(all(type(v) is int and v >= 0 for v in values), "usage missing")
        require(sum(values) == usage["total"][field], "usage mismatch")
    for v in usage.values():
        require(
            v["total_tokens"] == v["input_tokens"] + v["output_tokens"]
            and v["input_tokens"] == v["uncached_input"] + v["cached_input_tokens"],
            "inconsistent usage",
        )
    return {
        a: sum(usage[s]["total_tokens"] for s in ("plan", *extra))
        for a, extra in dict(
            text=["text", "second"], v7=[], fixed=[], v8=["revise"]
        ).items()
    }


def extra(cases, rows):
    """Compare candidate policies on the same holdout, training on local warmup only."""
    warm = [transfer.truth(c["local"]) for c in cases[:24]]
    pairs = ["".join(p) for p in combinations(transfer.CHECKS, 2)]
    best = max(pairs, key=lambda p: sum(bool(set(p) & k) for k in warm))
    held = cases[24:]

    def measure(policy):
        found = reads = false = 0
        for c in held:
            local, remote = map(transfer.truth, (c["local"], c["remote"]))
            for k in policy(c):
                reads += 1
                if k in local:
                    found += k in remote
                    false += k not in remote
                    break
        return dict(found=found, reads=reads, false=false)

    flags = {}
    for key in transfer.CHECKS:

        def present(c):
            return key in transfer.truth(c["remote"])

        flags[key] = dict(
            positive=sum(map(present, held)),
            **{
                a: sum(
                    present(c) and r[a]["answer"] == key
                    for c, r in zip(held, rows[24:])
                )
                for a in transfer.ARMS
            },
        )

    def counter(start):
        gain = loss = changes = 0
        for c, r in zip(cases[start:], rows[start:]):
            if c["next"] is None:
                continue
            nxt = next(k for k in c["rank"] if k != r["v8"]["path"][0])
            hit = transfer.truth(c["remote"])
            changes += nxt != c["next"]
            gain += c["next"] in hit and nxt not in hit
            loss += c["next"] not in hit and nxt in hit
        return dict(changes=changes, gain=gain, loss=loss)

    return dict(
        pair=best,
        warm_pair=measure(lambda _: best),
        title_only=measure(lambda c: c["rank"][:2]),
        scan=measure(lambda _: list(transfer.CHECKS)),
        flags=flags,
        local_switch_all=counter(0),
        local_switch_holdout=counter(24),
    )


def score(folder, replay=False):
    data = read(folder / "study.json")
    validate_public(data)
    scores, rows = transfer.score(folder, replay)
    scores["token_cost"] = accounting(data["usage"])
    require(
        scores["usage"]["revise"]["calls"] == scores["revisions"],
        "missing live revisions",
    )
    scores["exploratory"] = extra(data["cases"], data["rows"])
    return scores, rows


def validate_public(data):
    require(set(data) == {"cases", "rows", "usage"}, "unexpected columns")
    require(len(data["cases"]) == len(data["rows"]) == 120, "size")
    for i, (c, row) in enumerate(zip(data["cases"], data["rows"], strict=True)):
        keys = {"id", "local", "remote", "rank", "first", "next", "strong", "blind"}
        if c["first"] != "hit":
            keys.add("second")
        require(set(c) == keys and c["id"] == f"q{i:03}", "private or unordered case")
        require(
            type(c["blind"]) is str
            and len(c["blind"]) <= 4
            and set(c["blind"]) <= set(transfer.CHECKS),
            "unexpected judge output",
        )
        require(
            type(c["rank"]) is str
            and type(c["first"]) is str
            and (
                c["first"] == "hit"
                or (len(c["first"]) == 1 and c["first"] in c["rank"][1:])
            ),
            "malformed choice",
        )
        for t in row.values():
            require(
                set(t) == {"answer", "path", "witness"} and isinstance(t["path"], str),
                "unexpected trajectory",
            )
