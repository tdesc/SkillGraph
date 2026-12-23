"""Private live experiment. Execute one governor per six independent requests."""

from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import random
import subprocess
import sys
import time
from benchmarks.v9.trial import packet
import re
from skillgraph import v10
from skillgraph.study import read, require, unique_pairs
from skillgraph.study_v9 import local
from skillgraph.bench_v6 import digest
from skillgraph.bench_v4 import encode

HERE = Path(__file__).parent
ROOT = HERE.parents[1]

LETTERS = "ABCD"


def corpus(tasks):
    rng = random.Random(102031)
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


def ask(folder, tag, model, effort, payload, live):
    dst = folder / "raw" / tag
    if live and not dst.exists():
        from experiments.uc_inference_lab.uc_lab.providers import CommandProvider

        dst.mkdir()
        cmd = [
            os.environ["P"],
            str(Path(os.environ["C"]) / "scripts/glass_mind/storm_dev_stdio.py"),
            "--repo",
            os.environ["C"],
            "--audit-root",
            str(dst),
            "--model",
            model,
            "--provider-id",
            "dev_llm_codex",
            "--reasoning-effort",
            effort,
            "--timeout-s",
            "144",
        ]
        start = time.time_ns()
        res = CommandProvider(cmd, model, timeout_s=150)(encode(payload).encode())
        end = time.time_ns()
        raw = json.loads(res.raw) if res.raw else {}
        require(
            raw.get("status") == "ok"
            and raw.get("output_complete")
            and "turn.completed" in raw.get("event_types", []),
            "incomplete " + tag,
        )
        r = {
            k: raw.get(k)
            for k in (
                "requested_model",
                "served_model",
                "request_sha256",
                "usage",
                "raw_text",
            )
        }
        r.update(start=start, end=end, effort=effort)
        (dst / "response.json").write_text(encode(r))
        print(tag, round((end - start) / 1e9, 1), flush=True)
    r = read(dst / "response.json")
    (meta,) = dst.glob("*/metadata.json")
    ctrl = read(meta)["effective_generation_controls"]
    require(
        ctrl["reasoning_effort_requested"] == effort
        and ctrl["reasoning_effort_enforced"],
        "effort",
    )
    require(
        r["requested_model"] == model
        and r["request_sha256"] == digest(payload)
        and r["effort"] == effort,
        "receipt mismatch",
    )
    return json.loads(r["raw_text"], object_pairs_hook=unique_pairs), r


def cue(item):
    def words(text):
        return {x for x in re.findall(r"[^\W_]+", text.casefold()) if len(x) >= 3}

    paths = words(" ".join(item["paths"]))
    scores = {k: len(paths & words(v)) for k, v in item["titles"].items()}
    top = max(scores.values())
    return (
        max(scores, key=scores.get)
        if top and list(scores.values()).count(top) == 1
        else None
    )


def run(folder, live):
    data = corpus(read(folder / "cases.json"))
    require(len(data) == 96, "size")
    for c in data:
        c["cue"] = cue(c["semantic"])
        c["flags"] = local(c["local"])
    calls = []
    raw = {}
    bank = v10.Memory()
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
            out = v10.route(items, invoke, mode=arm, memory=bank, explore=exp)
            require(
                out["usage_complete"]
                and all(r["status"] == "answered" for r in out["results"].values()),
                f"invalid response {job}",
            )
            return selected, out, receipts

        jobs = [(a, b) for a in v10.MODES for b in range(4)]
        random.Random(102211 + wave).shuffle(jobs)
        with ThreadPoolExecutor(2) as pool:
            finished = list(pool.map(one, jobs))
        for selected, out, receipts in finished:
            for tag, r, entry in receipts:
                calls.append(entry)
                raw[tag] = r
            if out["mode"] == "adaptive" and wave < 2:
                bank.observe(out, {c["id"]: c["link"] for c in selected})
        previous = max(r["end"] for r in raw.values())
    for c in data:
        del c["semantic"]
    require(set(raw) == {p.name for p in (folder / "raw").iterdir()}, "orphan receipt")
    return dict(cases=data, calls=calls), digest(raw)


def freeze():
    names = [
        "skillgraph/" + n + ".py"
        for n in (
            "v10",
            "v9",
            "transfer",
            "study_v9",
            "bench_v4",
            "bench_v6",
            "study_v6",
            "study",
            "v4",
        )
    ]
    names += ["benchmarks/v10/" + n for n in ("trial.py", "prepare.py", "PLAN.md")]
    names += [
        "benchmarks/v9/trial.py",
        "benchmarks/transfer/inventory.py",
        "benchmarks/transfer/prepare.py",
    ]
    return {n: sha256((ROOT / n).read_bytes()).hexdigest() for n in names}


if __name__ == "__main__":
    folder = Path(os.environ["R"])
    sys.path.insert(0, os.environ["C"])
    require(Path(v10.__file__).resolve() == ROOT / "skillgraph/v10.py", "wrong runtime")
    snap = dict(
        base=subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        files=freeze(),
        inputs=digest(read(folder / "cases.json")),
    )
    print("runtime", snap["base"], snap["files"]["skillgraph/v10.py"], flush=True)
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
