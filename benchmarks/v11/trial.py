"""Private fresh v11 trial using the locked v10 adapter."""

from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import random
import subprocess
import sys
from benchmarks.v9.trial import packet
from benchmarks.v10.trial import ask, cue, freeze as previous_files
from skillgraph import v10, v11
from skillgraph.study import read, require
from skillgraph.study_v9 import local
from skillgraph.bench_v6 import digest
from skillgraph.bench_v4 import encode

HERE = Path(__file__).parent
ROOT = HERE.parents[1]

LETTERS = "ABCD"


def corpus(tasks):
    rng = random.Random(112031)
    ids = [f"q{i:02}" for i in range(96)]
    rng.shuffle(ids)
    data = []
    for i, task in enumerate(tasks):
        g = tasks[i // 4 * 4 : i // 4 * 4 + 4]
        titles = [x["title"] for x in g]
        rng.shuffle(titles)
        data.append(
            dict(
                id=ids[i],
                group=i // 4,
                link=LETTERS[titles.index(task["title"])],
                ambiguous=sum(x["paths"] == task["paths"] for x in g) > 1,
                local=task["local"],
                remote=task["remote"],
                semantic=dict(paths=task["paths"], titles=dict(zip(LETTERS, titles))),
            )
        )
    return data


def run(folder, live):
    data = corpus(read(folder / "cases.json"))
    require(len(data) == 96, "size")
    for c in data:
        c["cue"] = cue(c["semantic"])
        c["flags"] = local(c["local"])
    calls = []
    raw = {}
    bank = v10.Memory()
    paired = v11.Memory()
    previous = 0
    for wave in range(3):
        group = data[32 * wave : 32 * (wave + 1)]

        def one(job):
            arm, b = job
            selected = group[b::4]
            items = [
                dict(
                    id=c["id"],
                    scope="review",
                    choices=list(LETTERS),
                    evidence=c["semantic"],
                    cue=c["cue"],
                )
                for c in selected
            ]
            receipts = []

            def invoke(profile, batch):
                model, effort = v10.PROFILES[profile]
                tag = f"wave{wave}-{arm}-{b}-{len(receipts)}"
                supplied = {k: x["evidence"] for k, x in batch.items()}
                answers, r = ask(
                    folder, tag, model, effort, packet(tag, supplied, False), live
                )
                require(r["start"] > previous and r["end"] > r["start"], "chronology")
                if receipts:
                    require(r["start"] > receipts[-1][1]["end"], "premature followup")
                receipts.append(
                    (
                        tag,
                        r,
                        dict(
                            wave=wave,
                            arm=arm,
                            batch=b,
                            profile=profile,
                            answers=answers,
                            usage=r["usage"],
                        ),
                    )
                )
                return answers, r["usage"]

            exp = list(v10.PROFILES)[b] if wave == 0 and arm == "adaptive" else None
            out = (
                v11.route(items, invoke, memory=paired, calibrate=wave == 0)
                if arm == "v11"
                else v10.route(items, invoke, mode=arm, memory=bank, explore=exp)
            )
            require(
                out["usage_complete"]
                and all(r["status"] == "answered" for r in out["results"].values()),
                f"invalid response {job}",
            )
            return selected, out, receipts

        jobs = [(a, b) for a in v11.MODES for b in range(4)]
        random.Random(112211 + wave).shuffle(jobs)
        with ThreadPoolExecutor(2) as pool:
            finished = list(pool.map(one, jobs))
        for selected, out, receipts in finished:
            for tag, r, entry in receipts:
                calls.append(entry)
                raw[tag] = r
            if out["mode"] == "v11" and wave == 0:
                paired.observe(out, {c["id"]: c["link"] for c in selected})
            if out["mode"] == "adaptive" and wave < 2:
                bank.observe(out, {c["id"]: c["link"] for c in selected})
        previous = max(r["end"] for r in raw.values())
    for c in data:
        del c["semantic"]
    require(set(raw) == {p.name for p in (folder / "raw").iterdir()}, "orphan receipt")
    return dict(cases=data, calls=calls), digest(raw)


def freeze():
    names = [
        "skillgraph/v11.py",
        "benchmarks/v11/PLAN.md",
        "benchmarks/v11/trial.py",
        "benchmarks/v11/prepare.py",
    ]
    return {
        **previous_files(),
        **{n: sha256((ROOT / n).read_bytes()).hexdigest() for n in names},
    }


if __name__ == "__main__":
    folder = Path(os.environ["R"])
    sys.path.insert(0, os.environ["C"])
    require(Path(v11.__file__).resolve() == ROOT / "skillgraph/v11.py", "wrong runtime")
    snap = dict(
        base=subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        files=freeze(),
        inputs=digest(read(folder / "cases.json")),
    )
    print("runtime", snap["base"], snap["files"]["skillgraph/v11.py"], flush=True)
    pin = folder / "freeze.json"
    if not pin.exists():
        pin.write_text(encode(snap))
    require(read(pin) == snap, "drift")
    study, key = run(folder, True)
    require(
        freeze() == snap["files"] and (study, key) == run(folder, False),
        "private reconstruction",
    )
    for name, value in [
        ("study", study),
        ("manifest", dict(snap, study=digest(study), ledger=key)),
    ]:
        (HERE / (name + ".json")).write_text(
            json.dumps(value, indent=2, sort_keys=True) + "\n"
        )
