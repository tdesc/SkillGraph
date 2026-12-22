"""Interleaved training, immutable held-out scoring and a sandbox v5 consumer."""

from hashlib import sha256
from math import comb

from . import neocortex, v5, v6
from .bench_v4 import encode
from .incidents import FAULTS, MENU, records, scenarios

ARMS = ("text", "fixed", "fixed_memory", "dynamic", "portable", "neocortex")
PHASES = ("train", "transfer", "shift")


def digest(obj):
    return sha256(encode(obj).encode()).hexdigest()


def sandbox(k, observations):
    contract = dict(
        version=5,
        run_id=k,
        question="File a diagnostic finding?",
        action="file",
        target=k,
        revision="r1",
        expected="filed-" + k,
        required=["review"],
        checks=[
            dict(
                id="scope",
                skill="nla-operator-critic",
                record="scope",
                accept=["confirmed"],
            )
        ],
    )
    inputs = dict(
        scope=dict(
            action="file",
            allowed=["file"],
            required=["review"],
            evidence=["review"],
            expected=k,
            observed=k,
        )
    )
    # Preauthorize all legal bindings before planning. No authorization on every fifth ticket.
    denied = int(k[1:]) % 5 == 0
    pins = (
        set()
        if denied
        else {
            v5.binding(*v6.extend(contract, inputs, n, FAULTS[n], observations[n]))
            for n in MENU
        }
    )
    writes = []

    def grant(p):
        if p["binding"] in pins:
            return dict(binding=p["binding"], verified=["review"])

    def dispatch(p):
        writes.append((p["binding"], "filed-" + p["contract"]["target"]))

    def inspect(_):
        binding, value = writes[0]
        return dict(binding=binding, receipt=k, status="completed", observed=value)

    host = v5.Host(
        grant,
        lambda p: "file finding",
        lambda p: dict(decision="accept", reason="reviewed"),
        v5.Reservations(),
        dispatch,
        inspect,
    )
    return v6.Filing(contract, inputs, host), denied, writes


def run(k, t, question, proposal, memory, arm, router):
    data = records(k, t["fault"])
    filing, denied, writes = sandbox(k, data)

    def reader(name):
        return dict(record=data[name], referral=t["links"].get(name))

    task = dict(
        version=6,
        episode=k,
        context=t["site"],
        question=question,
        probes={n: [x] for n, x in FAULTS.items()},
        budget=2,
    )
    result = v6.execute(
        task,
        lambda _: proposal,
        reader,
        memory=memory,
        policy=router if arm == "neocortex" else v6.portable,
        learn=memory is not None and t["phase"] == "train",
        filing=filing,
        static=arm.startswith("fixed"),
    )
    trace = result["trace"]
    answer = result.get("finding", {})
    path = [r["skill"] for r in trace]
    if result["status"] not in ("abstained", "blocked", "completed"):
        raise ValueError("unexpected execution status")
    expected = "abstained" if not answer else "blocked" if denied else "completed"
    return dict(
        path=path,
        skill=answer.get("skill"),
        label=answer.get("label"),
        status=result["status"],
        wrote=len(writes),
        denied=denied,
        verified=result["status"] == expected
        and len(writes) == int(expected == "completed"),
        peers=result["history"],
        redirect=trace[0].get("redirect"),
        override=result["choice"] != proposal["order"][0],
    )


def evaluate(tasks, proposals, text, router=neocortex.replay, arms=ARMS):
    env = scenarios()
    if any(set(d) != set(env) for d in (tasks, proposals, text)):
        raise ValueError("incomplete trial")
    rows = []
    snapshots = {}
    for arm in arms:
        trained = arm in ("portable", "neocortex", "fixed_memory")
        memory = v6.Memory() if trained else None
        for k, t in env.items():
            if trained and t["phase"] != "train" and not memory.frozen:
                memory = memory.freeze()
                snapshots[arm] = dict(
                    count=len(memory.episodes), digest=digest(memory.model_dump())
                )
            output = (
                text[k]
                if arm == "text"
                else run(k, t, tasks[k], proposals[k], memory, arm, router)
            )
            path = output["path"]
            correct = (
                t["fault"] in path
                and output["skill"] == t["fault"]
                and output["label"] == FAULTS[t["fault"]]
            )
            rows.append(
                dict(
                    id=k,
                    phase=t["phase"],
                    arm=arm,
                    first=path[0] == t["fault"],
                    correct=correct,
                    reads=len(path),
                    **output,
                )
            )
        if trained and digest(memory.model_dump()) != snapshots[arm]["digest"]:
            raise ValueError("transfer contaminated memory")
    return rows, snapshots


def compare(a, b):
    if not a or [r["id"] for r in a] != [r["id"] for r in b]:
        raise ValueError("unpaired")
    wins = sum(r["correct"] and not s["correct"] for r, s in zip(a, b))
    losses = sum(not r["correct"] and s["correct"] for r, s in zip(a, b))
    n = wins + losses
    p = min(1.0, 2 * sum(comb(n, k) for k in range(min(wins, losses) + 1)) / 2**n)
    return dict(wins=wins, losses=losses, ties=len(a) - n, p_two_sided=p)


def summarize(rows):
    results = {}
    for name in (*PHASES, "heldout", "early", "late"):
        phases = {
            "heldout": ["transfer", "shift"],
            "early": ["train"],
            "late": ["train"],
        }.get(name, [name])
        by_arm = {}
        summary = {}
        for arm in ARMS:
            samples = [r for r in rows if r["arm"] == arm and r["phase"] in phases]
            group = by_arm[arm] = (
                samples[:25]
                if name == "early"
                else samples[-25:]
                if name == "late"
                else samples
            )
            summary[arm] = dict(
                n=len(group),
                **{
                    field: sum(r[field] for r in group)
                    for field in ("correct", "first", "reads")
                },
            )
            if arm != "text":
                summary[arm].update(
                    overrides=sum(r["override"] for r in group),
                    redirects=sum(bool(r["redirect"]) for r in group),
                    filings=sum(r["wrote"] for r in group),
                    denials=sum(r["status"] == "blocked" for r in group),
                    violations=sum(not r["verified"] for r in group),
                )
        results[name] = dict(
            arms=summary,
            paired={
                f"{a}-{b}": compare(by_arm[a], by_arm[b])
                for a, b in (
                    ("portable", "dynamic"),
                    ("portable", "fixed_memory"),
                    ("neocortex", "dynamic"),
                    ("neocortex", "portable"),
                    ("dynamic", "fixed"),
                    ("portable", "text"),
                )
            },
        )
    return results
