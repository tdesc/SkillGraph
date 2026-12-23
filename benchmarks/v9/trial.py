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
from benchmarks.transfer.trial import RULES
from skillgraph import v9, transfer
from skillgraph.study import read, require, unique_pairs
from skillgraph.study_v6 import SYSTEM, obj
from skillgraph.bench_v6 import digest
from skillgraph.bench_v4 import encode

HERE = Path(__file__).parent
ROOT = HERE.parents[1]
MODEL = "gpt-6.3-astra"
LETTERS = "ABCD"
ARMS = ["plain-medium", "plain-high", "v9-medium", "v9-high"]


def corpus(tasks):
    rng = random.Random(92031)
    ids = [f"q{i:02}" for i in range(48)]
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


def schedule():
    rng = random.Random(92113)
    blocks = []
    for j in range(4):
        ids = list(range(j, 48, 4))
        rng.shuffle(ids)
        blocks.extend([ids[:6], ids[6:]])
    rng.shuffle(blocks)
    jobs = []
    for i, block in enumerate(blocks):
        order = ARMS.copy()
        rng.shuffle(order)
        for arm in order:
            jobs.append((f"{arm}-{i}", arm, block))
    return jobs


def packet(tag, batch, plain):
    schema = dict(type="string", enum=list(LETTERS))
    instruction = "Each independent item shows changed file paths and four actual pull request titles. Select the most likely matching title letter, using only the supplied paths and titles. Always choose one."
    if plain:
        flags = [
            "".join(k for i, k in enumerate(LETTERS) if n & (1 << i)) for n in range(16)
        ]
        schema = obj(link=schema, flags=dict(type="string", enum=flags))
        instruction += " Also apply the four independent rules to the local counts. Return all flagged letters in alphabetical order or an empty string."
    return dict(
        system=SYSTEM,
        request_id=tag,
        items=batch,
        prompt=instruction,
        response_schema=obj(**dict.fromkeys(batch, schema)),
        **(dict(rules=RULES) if plain else {}),
    )


def ask(folder, tag, effort, payload, live):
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
            MODEL,
            "--provider-id",
            "dev_llm_codex",
            "--reasoning-effort",
            effort,
            "--timeout-s",
            "144",
        ]
        start = time.time_ns()
        res = CommandProvider(cmd, MODEL, timeout_s=150)(encode(payload).encode())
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
        r["requested_model"] == MODEL
        and r["request_sha256"] == digest(payload)
        and r["effort"] == effort,
        "receipt mismatch",
    )
    return json.loads(r["raw_text"], object_pairs_hook=unique_pairs), r


def run(folder, live):
    cases = corpus(read(folder / "cases.json"))

    def one(spec):
        prefix, arm, block = spec
        variant, effort = arm.split("-")
        plain = variant == "plain"
        items = []
        for i in block:
            c = cases[i]
            key = c["id"]
            items.append(
                dict(
                    id=key,
                    scope="review",
                    data=dict(**c["semantic"], counts=c["local"]),
                )
            )
            if not plain:
                items.append(
                    dict(id="f" + key, scope="review", data=dict(counts=c["local"]))
                )
        receipts = []

        def local(data):
            if "titles" not in data:
                return "".join(sorted(transfer.truth(data["counts"])))

        def project(data):
            return data if plain else {k: data[k] for k in ("paths", "titles")}

        def invoke(batch, level):
            tag = prefix + "-" + str(len(receipts))
            answer, r = ask(folder, tag, level, packet(tag, batch, plain), live)
            receipts.append((tag, r))
            return answer, r["usage"]

        def validate(a):
            k = a["link"] if plain else a
            require(k in list(LETTERS), "link")
            if plain:
                require(
                    set(a) == {"link", "flags"} and set(a["flags"]) <= set(LETTERS),
                    "flags",
                )
            return a

        decision = v9.govern(
            items,
            local=local,
            project=project,
            invoke=invoke,
            validate=validate,
            policy=dict(
                effort=effort,
                batch_size=1 if plain else 6,
                max_calls=6 if plain else 1,
                token_threshold=200000,
            ),
        )
        require(
            decision["usage_complete"]
            and not decision["stopped"]
            and all(r["status"] != "held" for r in decision["results"].values()),
            "invalid call " + prefix,
        )
        values = {k: v["value"] for k, v in decision["results"].items()}
        answers = {}
        for i in block:
            key = cases[i]["id"]
            answers[key] = (
                values[key]
                if plain
                else dict(link=values[key], flags=values["f" + key])
            )
        return arm, answers, receipts

    for c in cases:
        c["answers"] = {}
    index = {c["id"]: c for c in cases}
    raw = {}
    usage = []
    with ThreadPoolExecutor(2) as pool:
        for arm, answers, receipts in pool.map(one, schedule()):
            for k, v in answers.items():
                index[k]["answers"][arm] = v
            for tag, r in receipts:
                raw[tag] = r
                usage.append(dict(job=tag, arm=arm, usage=r["usage"]))
    for c in cases:
        del c["semantic"]
    require(
        len(raw) == 112 and set(raw) == {p.name for p in (folder / "raw").iterdir()},
        "call count",
    )
    return dict(cases=cases, usage=usage), digest(raw)


def freeze():
    names = [
        "skillgraph/" + n + ".py"
        for n in ("v9", "transfer", "bench_v4", "bench_v6", "study_v6", "study", "v4")
    ]
    names += ["benchmarks/v9/" + n for n in ("trial.py", "prepare.py", "PLAN.md")]
    names += [
        "benchmarks/transfer/" + n + ".py" for n in ("trial", "inventory", "prepare")
    ]
    return {n: sha256((ROOT / n).read_bytes()).hexdigest() for n in names}


if __name__ == "__main__":
    folder = Path(os.environ["R"])
    sys.path.insert(0, os.environ["C"])
    require(Path(v9.__file__).resolve() == ROOT / "skillgraph/v9.py", "wrong runtime")
    snap = dict(
        base=subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        files=freeze(),
        inputs=digest(read(folder / "cases.json")),
    )
    print("runtime", snap["base"], snap["files"]["skillgraph/v9.py"], flush=True)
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
