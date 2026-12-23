"""PR impact triage. Replay private-free counts and bounded choices on stock engines."""

from itertools import product
from . import v7, v8
from .bench_v6 import digest
from .evidence_v8 import seal
from .study import read, require
from .bench_v4 import encode

CHECKS = {
    "A": ("why-is-that", "gap"),
    "B": ("schema-contract-audit", "changed"),
    "C": ("fable-review", "contradicted"),
    "D": ("hypothesis-driven-closed-loop", "refuted"),
}
BY_NAME = {v[0]: k for k, v in CHECKS.items()}
ARMS = ("text", "v7", "fixed", "v8")


def truth(counts):
    src, tests = counts["A"]
    return {
        k
        for k, yes in dict(
            A=src > 0 and tests == 0,
            B=counts["B"] > 0,
            C=counts["C"] > 0,
            D=counts["D"] > 0,
        ).items()
        if yes
    }


def record(k, counts):
    if k == "A":
        src, tests = counts[k]
        return dict(
            chain=["change"] + (["test"] if src else []),
            witnessed=["change"] + (["test"] if tests else []),
        )
    if k == "B":
        return dict(
            version="1",
            read_version="1",
            required=["touches"],
            sent=dict(touches=0),
            received=dict(touches=counts[k]),
        )
    if k == "C":
        return dict(
            claims=["paths retained"],
            observed=[] if counts[k] else ["paths retained"],
            contradicted=["paths retained"] if counts[k] else [],
        )
    return dict(predictions={"deployment untouched": "0"}, observation=str(counts[k]))


def source(case, name, remote=False):
    data = record(BY_NAME[name], case["remote" if remote else "local"])
    # The evidence origins are the two acquired inventories. Serialize separately.
    text = "\n".join(
        f"{key}: {encode(value)}" for key, value in sorted(data.items(), reverse=remote)
    )
    return seal("remote" if remote else "local", case["id"], name, text)


def graph(case, arm, memory, choose):
    legacy = arm == "v7"
    spec = dict(
        version=7 if legacy else 8,
        episode=case["id"],
        context="review",
        question=case.get("title", "Private change"),
        probes={n: [x] for n, x in CHECKS.values()},
        budget=2,
    )
    order = [CHECKS[c][0] for c in case["rank"]]

    def plan(_):
        return dict(order=order, confident=case["strong"])

    def revise(packet):
        step = packet["checked"][0]
        key = BY_NAME[step["skill"]]
        answer = choose(
            dict(
                first=key,
                counts=case["local"][key],
                label=step["label"],
                allowed=[BY_NAME[n] for n in packet["remaining"]],
            )
        )
        return CHECKS[answer][0]

    if legacy:
        out = v7.execute(
            spec,
            plan,
            lambda n: dict(record=record(BY_NAME[n], case["local"])),
            memory=memory,
            learn=True,
        )
    else:
        out = v8.execute(
            spec,
            plan,
            lambda n: source(case, n),
            lambda n: source(case, n, True),
            revise=revise if arm == "v8" else None,
            memory=memory,
            learn=True,
        )
    require(
        out["status"] in ("diagnosed", "abstained", "conflict"), "unexpected graph stop"
    )
    path = "".join(BY_NAME[s["skill"]] for s in out["trace"])
    witness = out.get("confirmation", {}).get("status")
    return dict(
        path=path,
        answer=path[-1] if out["status"] == "diagnosed" else "",
        witness=witness,
    )


def textual(case):
    a = case["first"]
    if a == "hit":
        return dict(path=case["rank"][0], answer=case["rank"][0], witness=None)
    require(
        a in case["rank"][1:] and type(case["second"]) is bool,
        "invalid text continuation",
    )
    return dict(
        path=case["rank"][0] + a, answer=a if case["second"] else "", witness=None
    )


def execute(cases, choose):
    states = {"v7": v7.Memory(), "fixed": v8.Memory(), "v8": v8.Memory()}
    rows = []
    for c in cases:
        row = {"text": textual(c)}
        for arm, m in states.items():
            row[arm] = graph(c, arm, m, lambda packet: choose(c, packet))
        rows.append(row)
    return rows


def paired(rows, a, b):
    diffs = [0] * 8
    wins = losses = 0
    for i, r in enumerate(rows):
        d = int(r[a]) - int(r[b])
        diffs[i // 12] += d
        wins += d > 0
        losses += d < 0
    extreme = sum(
        abs(sum(x * y for x, y in zip(diffs, s))) >= abs(sum(diffs))
        for s in product([-1, 1], repeat=8)
    )
    return dict(wins=wins, losses=losses, blocks=diffs, p=extreme / 256)


def analyze(cases, rows):
    require(len(cases) == len(rows) == 120, "expected 120 PRs")
    require(len({c["id"] for c in cases}) == 120, "duplicate episode")
    for c, r in zip(cases, rows):
        require(sorted(c["rank"]) == list(CHECKS) and type(c["strong"]) is bool, "rank")
        for field in ("local", "remote"):
            x = c[field]
            require(
                set(x) == set(CHECKS)
                and len(x["A"]) == 2
                and all(
                    type(v) is int and v >= 0 for v in [*x["A"], x["B"], x["C"], x["D"]]
                ),
                "counts",
            )
        require(set(r) == set(ARMS) and textual(c) == r["text"], "arms")
        for arm, t in r.items():
            p = t["path"]
            require(
                1 <= len(p) <= 2 and len(set(p)) == len(p) and set(p) <= set(CHECKS),
                "path",
            )
            require(t["answer"] in ("", p[-1]), "unread claim")
            if arm != "text":
                local = truth(c["local"])
                require(not (set(p[:-1]) & local), "continued after hit")
                hit = p[-1] in local
                require(hit or len(p) == 2, "premature stop")
                check = arm != "v7" and hit
                confirmed = check and p[-1] in truth(c["remote"])
                expected = "confirmed" if confirmed else "conflict" if check else None
                require(
                    t["witness"] == expected
                    and t["answer"]
                    == (p[-1] if confirmed or (arm == "v7" and hit) else ""),
                    "unchecked finding",
                )
        require(c["next"] == (r["v8"]["path"][1:] or None), "unexecuted revision")

    def phase(start):
        cases1 = cases[start:]
        rows1 = rows[start:]
        keys = [truth(c["remote"]) for c in cases1]
        ok = [{a: r[a]["answer"] in k for a in ARMS} for r, k in zip(rows1, keys)]
        counts = {}
        for a in ARMS:
            rr = [r[a] for r in rows1]
            counts[a] = dict(
                found=sum(r[a] for r in ok),
                first=sum(t["path"][0] in k for t, k in zip(rr, keys)),
                false=sum(
                    bool(t["answer"]) and t["answer"] not in k for t, k in zip(rr, keys)
                ),
                abstain=sum(not t["answer"] for t in rr),
                reads=sum(len(t["path"]) for t in rr),
                witnesses=sum(bool(t["witness"]) for t in rr),
            )
        return dict(
            n=len(keys),
            positive=sum(map(bool, keys)),
            multi=sum(len(k) > 1 for k in keys),
            flags={a: sum(a in k for k in keys) for a in CHECKS},
            counts=counts,
            paired={a: paired(ok, "v8", a) for a in ARMS[:-1]} if start else {},
        )

    changed = sum(
        bool(c["next"])
        and c["next"] != next(n for n in c["rank"] if n != r["v8"]["path"][0])
        for c, r in zip(cases, rows)
    )
    return dict(
        all=phase(0),
        holdout=phase(24),
        changed=changed,
        revisions=sum(bool(c["next"]) for c in cases),
        different_counts=sum(c["local"] != c["remote"] for c in cases),
        different_flags=sum(truth(c["local"]) != truth(c["remote"]) for c in cases),
        blind_agree=sum(
            "".join(sorted(truth(c["remote"]))) == c["blind"] for c in cases
        ),
    )


def score(folder, replay=False):
    study = read(folder / "study.json")
    require(digest(study) == read(folder / "manifest.json")["study"], "study changed")
    cases = study["cases"]
    rows = study["rows"]
    result = analyze(cases, rows)
    if replay:
        require(execute(cases, lambda c, _: c["next"]) == rows, "replay mismatch")
    require(result == read(folder / "results.json"), "score changed")
    return dict(result, usage=study["usage"]), [
        dict(id=c["id"], **r) for c, r in zip(cases, rows)
    ]
