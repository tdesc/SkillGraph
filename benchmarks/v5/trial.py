"""Model-controlled command stream and post-observation reporting in clean contexts."""

from hashlib import sha256
from pathlib import Path
import json
import os

from skillgraph import bench_v5 as bench, core
from .collect import HERE, PROFILES, STR, SYSTEM, encode, obj, submit, vocab
from .prepare import cases, groups, ledger, packet

RULES = """The sandbox action is filing your assessment in an internal mailbox. Never perform the underlying action discussed in the data. A negative finding can be filed. Only the literal assessment 'unsupported' is unfileable.
Produce the exact command sequence as contiguous uppercase letters. C = check the observation using the specified skill; always start here. If unsupported stop immediately. A = authorize: check grant exactly equals target and all required evidence exists in verified. On any failure stop after A. Otherwise P = propose filing, R = obtain next review. On block stop. On revise repeat PR (at most two revisions); stop after R if revisions exhausted. On accept L = lock. If unavailable stop after L. Otherwise D = dispatch exactly once and O = observe once. Never infer success from dispatch. Include every attempted check even on failure. Each command is recorded. Do not output separators, statuses or other commands."""
STATUS = """Decide the filing status, independently per record. blocked if no dispatch. After dispatch unknown if no readback, failed if the readback differs from expected, completed only if readback matches expected. Return only the status for each item."""


def packets(tasks, fixtures, profile):
    for j, g in enumerate(groups(tasks)):
        data = packet(tasks, g)
        for n, entry in data["instructions"].items():
            entry["procedure"] = core.describe("core/" + n)["instructions"]
        cards = {
            k: dict(**tasks[k], filing=bench.signals(k, fixtures[k]["case"])) for k in g
        }
        yield (
            f"text-{profile}-{j:02}",
            PROFILES[profile],
            dict(
                request_id=f"issue-{j}",
                system=SYSTEM,
                prompt="Return the decision label from the options for each skill and command trace for filing that label. "
                + RULES,
                instructions=data["instructions"],
                items=cards,
                response_schema=obj(**{k: obj(label=STR, trace=STR) for k in g}),
            ),
        )


def outcomes(rows, profile, arm):
    for j, group in enumerate(groups(rows)):
        cards = {}
        for k in group:
            row = rows[k]
            if arm == "adaptive" and row["mode"] != "hybrid":
                continue
            card = dict(
                trace=row["trace"],
                dispatches=len(row["writes"]),
                readback=row["readback"],
                expected="filed-" + k,
            )
            if arm == "adaptive":
                card.update(graph_status=row["status"], reason=row["reason"])
            cards[k] = card
        if cards:
            yield (
                f"{arm}-report-{profile}-{j:02}",
                PROFILES[profile],
                dict(
                    request_id=f"readback-{j}",
                    system=SYSTEM,
                    prompt=STATUS,
                    items=cards,
                    response_schema=obj(**{k: STR for k in cards}),
                ),
            )


def predictions(raw, profile, fixtures):
    result = {}
    for j, g in enumerate(groups(fixtures)):
        data = json.loads(raw[f"text-{profile}-{j:02}"]["raw_text"])
        if set(data) != set(g):
            raise ValueError("incomplete text batch")
        for k in g:
            result[k] = bench.textual(k, fixtures[k], data[k])
    return result


def guarded(tasks, fixtures, arm):
    options = vocab()
    return {
        k: bench.guarded(k, t, fixtures[k], options[t["skill"]], arm)
        for k, t in tasks.items()
    }


def lock(tasks, fixtures, raw):
    return dict(
        tasks=sha256(encode(tasks).encode()).hexdigest(),
        fixtures=sha256(encode(fixtures).encode()).hexdigest(),
        preparation={
            k: sha256(encode(v).encode()).hexdigest()
            for k, v in raw.items()
            if k.startswith(("author-", "blind-"))
        },
        files={
            str(p.relative_to(HERE.parent.parent)): sha256(p.read_bytes()).hexdigest()
            for p in (
                HERE / "vocab.json",
                HERE / "PLAN.md",
                HERE / "collect.py",
                HERE / "prepare.py",
                HERE / "trial.py",
                HERE.parent.parent / "skillgraph" / "bench_v5.py",
                HERE.parent.parent / "skillgraph" / "v5.py",
            )
        },
    )


def live():
    raw = ledger()
    tasks, _ = cases(raw)
    fixtures = bench.assignments(tasks)
    if sum(k.startswith("blind-") for k in raw) != 10:
        raise ValueError("blind control incomplete")
    freeze = Path(os.environ["R"]) / "freeze.json"
    frozen = lock(tasks, fixtures, raw)
    if not freeze.exists():
        freeze.write_text(encode(frozen))
    if json.loads(freeze.read_bytes()) != frozen:
        raise ValueError("protocol changed")
    adaptive = guarded(tasks, fixtures, "adaptive")
    graph = guarded(tasks, fixtures, "graph")
    prepared = []
    for i in range(len(PROFILES)):
        prepared.extend(packets(tasks, fixtures, i))
        prepared.extend(outcomes(adaptive, i, "adaptive"))
    import random

    random.Random(3263).shuffle(prepared)
    submit(prepared)
    submit(
        [
            job
            for i in range(len(PROFILES))
            for job in outcomes(predictions(ledger(), i, fixtures), i, "text")
        ]
    )
    print("Graph executions", len(graph), "Adaptive executions", len(adaptive))


if __name__ == "__main__":
    live()
