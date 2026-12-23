"""Private acquisition and replay. Only numeric observations and bounded choices leave the host."""

import itertools
import json
import os
from pathlib import Path
import random
import subprocess
import shutil
import time
from hashlib import sha256
from benchmarks.v5.collect import submit
from skillgraph import transfer as t
from skillgraph.study import read, require, usage
from skillgraph.bench_v6 import digest
from skillgraph.study_v6 import obj, SYSTEM, SOL, STR

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).parent
RULES = {
    "A": "Count [non-test runtime sources under app, crates or scripts, standalone test paths]. Flag only when sources > 0 and tests == 0.",
    "B": "Count config or interface paths (configs, protos, .proto, Cargo.toml, pyproject.toml or requirements.txt). Flag above zero.",
    "C": "Count disappeared paths including renames away. Flag above zero.",
    "D": "Count deploy, ops, workflow or Dockerfile / docker-compose paths. Flag above zero.",
}


def choice(items):
    return dict(type="string", enum=list(items))


def collect(folder, run):
    inputs = read(folder / "input.json")
    require(len(inputs) == 120, "size")
    cases = {
        f"q{i:03}": dict(id=f"q{i:03}", title=title, local=a, remote=b, next=None)
        for i, (title, a, b) in enumerate(inputs)
    }
    ids = list(cases)
    random.Random(1837).shuffle(ids)
    groups = [ids[i : i + 10] for i in range(0, len(ids), 10)]
    raw = {}

    def request(stage, num, prompt, items, schema):
        tag = f"{stage}-{num:03}"
        return (
            tag,
            ("gpt-6.1-terra" if stage == "audit" else SOL),
            dict(
                system=SYSTEM,
                request_id="transfer-" + tag,
                rules=RULES,
                prompt=prompt,
                items=items,
                response_schema=obj(**schema),
            ),
        )

    def exchange(jobs):
        if run:
            for attempt in range(3):
                for tag, model, packet in jobs:
                    p = folder / "raw" / tag
                    if p.exists() and not (p / "decision.json").exists():
                        (entry,) = p.glob("*/metadata.json")
                        meta = read(entry)
                        require(
                            meta["status"] == "failed"
                            and "turn.completed" not in meta["event_types"]
                            and meta["request_sha256"] == digest(packet),
                            "unresolved partial",
                        )
                        shutil.move(p, folder / f"failed-{tag}-{time.time_ns()}")
                try:
                    submit(jobs)
                    break
                except RuntimeError as err:
                    if attempt == 2 or "provider_error" not in str(err):
                        raise
                    time.sleep(2)
        out = {}
        for tag, model, packet in jobs:
            r = read(folder / "raw" / tag / "decision.json")
            require(
                r["status"] == "ok"
                and r["request_sha256"] == digest(packet)
                and r["requested_model"] == model
                and "turn.completed" in r["event_types"],
                "call failed",
            )
            require(
                tag not in raw and r["ended_ns"] > r["started_ns"],
                "duplicate or timing",
            )
            raw[tag] = r
            replies = json.loads(r["raw_text"])
            require(set(replies) == set(packet["items"]), "missing item")
            out.update(replies)
        return out

    ranks = ["".join(p) for p in itertools.permutations(RULES)]
    proposals = exchange(
        [
            request(
                "plan",
                i,
                "From only each original change title rank the four reviews by likelihood of finding a flag. Two inspections maximum. Strong only when concrete evidence favors the first. No additional clues.",
                {k: cases[k]["title"] for k in g},
                {k: obj(rank=choice(ranks), strong=dict(type="boolean")) for k in g},
            )
            for i, g in enumerate(groups)
        ]
    )
    for k, c in cases.items():
        c.update(proposals[k])
    jobs = []
    for i, g in enumerate(groups):
        items = {}
        schema = {}
        for k in g:
            c = cases[k]
            key = c["rank"][0]
            items[k] = dict(
                title=c["title"], first=key, counts=c["local"][key], order=c["rank"]
            )
            schema[k] = choice(["hit", *c["rank"][1:]])
        jobs.append(
            request(
                "text",
                i,
                "Read the first inspection. Return hit if it establishes a flag by its rule, otherwise choose one different letter as the best second inspection.",
                items,
                schema,
            )
        )
    replies = exchange(jobs)
    jobs = []
    for i, g in enumerate(groups):
        items = {}
        for k in g:
            c = cases[k]
            key = c["first"] = replies[k]
            if key != "hit":
                items[k] = dict(check=key, counts=c["local"][key])
        if items:
            jobs.append(
                request(
                    "second",
                    i,
                    "Does this inspected count establish the flag defined for its check? Return true or false.",
                    items,
                    {k: dict(type="boolean") for k in items},
                )
            )
    for k, v in exchange(jobs).items():
        cases[k]["second"] = v

    def choose(c, packet):
        key = c["id"]
        job = request(
            "revise",
            int(key[1:]),
            "The first inspection found no flag. Select one remaining letter for the final inspection using only this actual observation and the original title.",
            {key: dict(packet, title=c["title"], order=c["rank"])},
            {key: choice(packet["allowed"])},
        )
        c["next"] = exchange([job])[key]
        return c["next"]

    rows = t.execute(list(cases.values()), choose)
    audit = exchange(
        [
            request(
                "audit",
                i,
                "Independently apply all four rules to each full numerical inventory. Return the letters of all flags alphabetically, or an empty string if none.",
                {k: cases[k]["remote"] for k in g},
                {k: STR for k in g},
            )
            for i, g in enumerate(groups)
        ]
    )
    end = 0
    for stage in ("plan", "text", "second", "revise", "audit"):
        stage_calls = [r for k, r in raw.items() if k.startswith(stage + "-")]
        if stage_calls:
            require(min(r["started_ns"] for r in stage_calls) > end, "out of order")
            end = max(r["ended_ns"] for r in stage_calls)
        if stage == "revise":
            require(
                all(
                    x["ended_ns"] < y["started_ns"]
                    for x, y in zip(stage_calls, stage_calls[1:])
                ),
                "concurrent revisions",
            )
    for k, c in cases.items():
        del c["title"]
        c["blind"] = audit[k]
        require(set(c["blind"]) <= set(RULES), "unexpected judge text")
    require(
        set(raw) == {p.parent.name for p in (folder / "raw").glob("*/decision.json")},
        "orphan call",
    )
    stats = {
        mode: usage(v for k, v in raw.items() if k.startswith(mode + "-"))
        for mode in ("plan", "text", "second", "revise", "audit")
    }
    stats["total"] = usage(raw.values())
    return dict(cases=list(cases.values()), rows=rows, usage=stats), digest(raw)


def freeze():
    names = [
        "skillgraph/" + p + ".py"
        for p in (
            "transfer",
            "v4",
            "v5",
            "v6",
            "v7",
            "v8",
            "engineering",
            "evidence_v8",
            "study_v6",
            "bench_v6",
            "bench_v4",
        )
    ]
    names += [
        "benchmarks/transfer/" + p for p in ("trial.py", "inventory.py", "PLAN.md")
    ]
    return {n: sha256((ROOT / n).read_bytes()).hexdigest() for n in names}


def main():
    folder = Path(os.environ["R"])
    require(
        Path(t.__file__).resolve() == ROOT / "skillgraph/transfer.py", "wrong runtime"
    )
    snapshot = dict(
        base=subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        files=freeze(),
        input=digest(read(folder / "input.json")),
    )
    print(
        "runtime",
        snapshot["base"],
        snapshot["files"]["skillgraph/transfer.py"],
        flush=True,
    )
    pin = folder / "snapshot.json"
    if not pin.exists():
        pin.write_text(json.dumps(snapshot))
    require(snapshot == read(pin), "drift")
    study, receipt = collect(folder, True)
    result = t.analyze(study["cases"], study["rows"])
    require(collect(folder, False) == (study, receipt), "replay")
    require(snapshot["files"] == freeze(), "source drift")
    manifest = dict(
        snapshot,
        ledger=receipt,
        study=digest(study),
        interruptions=len(list(folder.glob("failed-*"))),
    )
    for file, value in [("results", result), ("study", study), ("manifest", manifest)]:
        (HERE / (file + ".json")).write_text(
            json.dumps(value, indent=2, sort_keys=True) + "\n"
        )
    print("verified", len(study["cases"]), flush=True)


if __name__ == "__main__":
    main()
