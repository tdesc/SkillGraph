"""Chronological online experiment with per-arm feedback and a 2×2×2 comparison."""

from itertools import product
from statistics import median
from . import v6, v7
from .incidents import FAULTS, records
from .bench_v6 import sandbox, digest
from .stream_v7 import SITES, scenarios
from .study import require

CELLS = ["".join(bits) for bits in product("01", repeat=3)]
GRAPHS = ["cold", "v6_frozen", "v6_online", "v7_frozen", *CELLS]
ARMS = ["text", *GRAPHS]


def policy(bits):
    return v7.Policy(
        **dict(
            zip(("detect", "forget", "compete"), [b == "1" for b in bits], strict=True)
        )
    )


def graph_stream(arm, questions, proposals):
    legacy = arm in ("cold", "v6_frozen", "v6_online")
    engine = v6 if legacy else v7
    memory = (
        None
        if arm == "cold"
        else v6.Memory()
        if legacy
        else v7.Memory(policy=policy("111" if arm == "v7_frozen" else arm))
    )
    frozen = None
    for k, t in scenarios().items():
        if arm.endswith("_frozen") and frozen is None and t["round"] > 10:
            memory = memory.freeze()
            frozen = digest(memory.model_dump())
        data = records(k, t["fault"])
        filing, denied, writes = sandbox(k, data)

        def reader(name):
            return dict(record=data[name], referral=t["links"].get(name))

        task = dict(
            version=6 if legacy else 7,
            episode=k,
            context=t["site"],
            question=questions[k],
            probes={n: [x] for n, x in FAULTS.items()},
            budget=2,
        )
        out = engine.execute(
            task,
            lambda _: proposals[k],
            reader,
            memory=memory,
            learn=memory is not None and frozen is None,
            filing=filing,
        )
        finding = out.get("finding", {})
        expected = "abstained" if not finding else "blocked" if denied else "completed"
        status = out["status"]
        feedback = out.get("feedback") or {}
        decision = out.get("decision", {})
        yield (
            k,
            dict(
                path=[r["skill"] for r in out["trace"]],
                skill=finding.get("skill"),
                label=finding.get("label"),
                status=status,
                writes=len(writes),
                denied=denied,
                verified=status == expected
                and len(writes) == int(expected == "completed"),
                alarm=feedback.get("alarm", False),
                expert=decision.get("expert"),
                quarantine=decision.get("quarantine", 0),
                retained=feedback.get("retained"),
                pressure=feedback.get("pressure"),
                history=out["history"],
            ),
        )
    if frozen:
        require(digest(memory.model_dump()) == frozen, "frozen memory changed")


def evaluate_cell(arm, questions, proposals):
    return dict(graph_stream(arm, questions, proposals))


def rows_for(arm, output):
    env = scenarios()
    require(set(output) == set(env), "missing case")
    for k, t in env.items():
        r = output[k]
        path = r["path"]
        require(1 <= len(path) <= 2 and len(path) == len(set(path)), "invalid reads")
        correct = (
            t["fault"] in path
            and r["skill"] == t["fault"]
            and r["label"] == FAULTS[t["fault"]]
        )
        yield dict(
            id=k,
            site=t["site"],
            kind=t["kind"],
            round=t["round"],
            arm=arm,
            first=path[0] == t["fault"],
            correct=correct,
            **r,
        )


def group(r):
    if r["round"] <= 10:
        return "warm"
    if r["kind"] == "stable":
        return "stable"
    return "shift" if r["round"] <= 20 else r["kind"]


def counts(rows):
    return dict(
        n=len(rows),
        hits=sum(r["correct"] for r in rows),
        first=sum(r["first"] for r in rows),
        reads=sum(len(r["path"]) for r in rows),
        alerts=sum(r.get("alarm", False) for r in rows),
    )


def delays(rows):
    alerts = {}
    recovery = {}
    for site in SITES:
        for period in ("shift", "return"):
            window = [r for r in rows if r["site"] == site and group(r) == period]
            if not window:
                continue
            key = f"{site}-{period}"
            alerts[key] = next(
                (j + 1 for j, r in enumerate(window) if r.get("alarm")), None
            )
            recovery[key] = next(
                (
                    j + 2
                    for j, (a, b) in enumerate(zip(window, window[1:]))
                    if a["first"] and b["first"]
                ),
                None,
            )

    def stats(mapping):
        times = [x for x in mapping.values() if x]
        return dict(
            count=len(times), median=median(times) if times else None, delays=mapping
        )

    return dict(detection=stats(alerts), recovery=stats(recovery))


def paired(a, b):
    require([r["id"] for r in a] == [r["id"] for r in b], "unpaired")
    diffs = {s: 0 for s in sorted({r["site"] for r in a})}
    wins = losses = 0
    for x, y in zip(a, b):
        d = int(x["correct"]) - int(y["correct"])
        wins += d > 0
        losses += d < 0
        diffs[x["site"]] += d
    total = abs(sum(diffs.values()))
    extreme = sum(
        abs(sum(s * v for s, v in zip(signs, diffs.values()))) >= total
        for signs in product([-1, 1], repeat=len(diffs))
    )
    return dict(
        wins=wins,
        losses=losses,
        ties=len(a) - wins - losses,
        by_site=diffs,
        p_site=extreme / 2 ** len(diffs),
    )


def summarize(rows):
    arms = {arm: [r for r in rows if r["arm"] == arm] for arm in ARMS}
    require(all(len(rr) == 360 for rr in arms.values()), "missing rows")
    require(
        all(
            a["path"] == b["path"] and a["status"] == b["status"]
            for a, b in zip(arms["000"], arms["v6_online"])
        ),
        "all-off parity failed",
    )
    phases = {}
    for name in ("warm", "shift", "stable", "persist", "return", "post"):
        samples = {
            arm: [
                r
                for r in rr
                if (r["round"] > 10 if name == "post" else group(r) == name)
            ]
            for arm, rr in arms.items()
        }
        results = {arm: counts(rr) for arm, rr in samples.items()}
        effects = {}
        for i, switch in enumerate("DFS"):
            effects[switch] = {
                m: sum(
                    (1 if cell[i] == "1" else -1) * results[cell][m] for cell in CELLS
                )
                / 4
                for m in ("hits", "first", "reads")
            }
        phases[name] = dict(
            arms=results,
            effects=effects,
            full_vs_v6=paired(samples["111"], samples["v6_online"]),
        )
    return dict(
        phases=phases,
        timing={arm: delays(rr) for arm, rr in arms.items()},
        violations=sum(not r.get("verified", True) for r in rows),
        rows_sha256=digest(rows),
    )
