"""Recompute the evidence and prompt hashes without making any model calls."""

import json
from .run import (
    NAMES,
    HERE,
    PLAN,
    BUILTINS,
    compile_skill,
    digest,
    observe,
    prompt,
    feedback,
)
from .score import load_records, score


def audit(path, single=False):
    score(path, single)
    records = load_records(path)
    tasks = json.loads((HERE / "tasks.json").read_text())
    graphs = {name: compile_skill(BUILTINS / name) for name in NAMES[1:]}
    size = 1 if single else PLAN["batch"]
    checked = 0
    for (arm, batch), data in records.items():
        items = tasks[batch * size : (batch + 1) * size]
        rows = data["rows"]
        expected = []
        observations = None
        if arm in "CDE":
            expected.append(prompt(arm, items, routing=True))
            observations = []
            for row, item in zip(rows, items, strict=True):
                obs = observe(graphs, row["route"], item["data"])
                if row["observation"] != obs:
                    raise ValueError(f"{arm}-{batch}: inconsistent graph evidence")
                observations.append(obs)
        answer = prompt(arm, items, observations=observations)
        expected.append(answer)
        flags = []
        for row in rows:
            note = feedback(row["draft"], row["observation"]) if arm == "E" else None
            if row["feedback"] != note or (not note and row["answer"] != row["draft"]):
                raise ValueError(f"{arm}-{batch}: invalid revision")
            flags.append((row["draft"], note))
        if any(note for _, note in flags):
            expected.append(
                answer
                + "\nPrevious answers and SkillBench feedback in order:\n"
                + json.dumps(flags)
                + f"\nRevise flagged answers only. Return the complete JSON array of {size} labels."
            )
        if [digest(p) for p in expected] != [c["prompt_sha256"] for c in data["calls"]]:
            raise ValueError(f"{arm}-{batch}: inconsistent prompt hashes")
        checked += len(expected)
    return checked


def gateway():
    """Match the published larger-model receipts against the two studies."""
    ledger = [
        json.loads(line) for line in (HERE / "gateway.jsonl").read_text().splitlines()
    ]
    unused = {(e["run"], e["ref"]): e for e in ledger}
    if len(ledger) != len(unused) or len(
        {(e["ts"], e["latency_ms"]) for e in ledger}
    ) != len(ledger):
        raise ValueError("Duplicate gateway receipt")
    for run, name in [("predictions", "primary"), ("single", "single")]:
        for (arm, batch), data in load_records(HERE / (name + ".jsonl")).items():
            if arm != "S":
                continue
            entry = unused.pop((run, f"S-{batch}"))
            call = data["calls"][0]
            if (
                entry["model"] != PLAN["strong"]
                or entry["completion_tokens"] != call["output_tokens"]
                or entry["prompt_tokens"] != call["input_tokens"]
                or abs(entry["latency_ms"] - 1000 * call["seconds"]) >= 2000
            ):
                raise ValueError("Inconsistent gateway receipt")
    if unused:
        raise ValueError("Unexpected gateway receipts")
    return len(ledger)


if __name__ == "__main__":
    for name in ("primary", "single"):
        print(
            name, audit(HERE / (name + ".jsonl"), name == "single"), "prompts verified"
        )
    print(gateway(), "gateway records matched")
