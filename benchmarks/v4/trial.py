"""Frozen public inputs, request order and Inference Lab transport. No key access."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import sys
import time

from skillgraph.bench_v4 import encode, packet

HERE = Path(__file__).parent
PLAN = json.loads((HERE / "plan.json").read_text())


def groups():
    singles = []
    for t in json.loads((HERE.parent / "core230/tasks.json").read_text()):
        singles.append(
            dict(
                id=t["id"],
                question=t["question"],
                records={"a": t["data"]},
                options={"a": ["-" if s == "unsupported" else s for s in t["options"]]},
            )
        )
    multi = json.loads((HERE / "composition.json").read_text())
    for name, tasks, n in [("core", singles, 23), ("compose", multi, 10)]:
        for i in range(0, len(tasks), n):
            yield f"{name}-{i // n:02}", tasks[i : i + n]


def jobs():
    models = PLAN["models"]
    for j, (group, items) in enumerate(groups()):
        arms = "ATFMV" if group.startswith("compose") else "ATFV"
        for i in range(len(arms)):
            arm = arms[(i + j) % len(arms)]
            raw = encode(packet(items, arm, group)).encode()
            for k in range(len(models)):
                model = models[(k + i + j) % len(models)]
                yield f"{group}-{arm}-{model}", model, group, arm, raw


def infer(args, job):
    from experiments.uc_inference_lab.uc_lab.providers import CommandProvider

    tag, model, group, arm, raw = job
    work = args.out / tag
    work.mkdir()
    cmd = [
        str(args.python),
        str(args.lab / "scripts/glass_mind/storm_dev_stdio.py"),
        "--repo",
        str(args.lab),
        "--audit-root",
        str(work),
        "--model",
        model,
        "--provider-id",
        "dev_llm_codex",
        "--reasoning-effort",
        PLAN["effort"],
        "--timeout-s",
        "144",
    ]
    start = time.time_ns()
    res = CommandProvider(cmd, model, timeout_s=150)(raw)
    end = time.time_ns()
    reply = json.loads(res.raw) if res.raw else dict(status=res.status)
    if (
        reply.get("status") != "ok"
        or not reply.get("output_complete")
        or reply.get("requested_model") != model
        or reply.get("request_sha256") != sha256(raw).hexdigest()
    ):
        raise RuntimeError((tag, reply.get("status"), reply.get("error")))
    row = {
        k: reply.get(k)
        for k in (
            "requested_model",
            "served_model",
            "usage",
            "status",
            "request_sha256",
            "submitted_prompt_sha256",
            "event_types",
            "raw_text",
        )
    }
    row.update(job=tag, group=group, arm=arm, started_ns=start, ended_ns=end)
    with (work / "decision.json").open("x") as out:
        out.write(encode(row) + "\n")
    print(tag, round((end - start) / 1e9, 1), time.strftime("%H:%M:%S"), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--lab", type=Path, required=True, help="Trusted host Inference Lab checkout"
    )
    parser.add_argument(
        "--python",
        type=Path,
        required=True,
        help="Absolute path to the host Python launcher",
    )
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    args.lab = args.lab.resolve(strict=True)
    if not args.python.is_absolute() or not args.python.is_file():
        parser.error("expected an absolute Python launcher")
    sys.path.insert(0, str(args.lab))
    args.out.mkdir(exist_ok=args.resume, parents=True)
    deadline = time.monotonic() + 3600
    pending = []
    for job in jobs():
        work = args.out / job[0]
        if args.resume and (work / "decision.json").exists():
            continue
        if work.exists():
            raise RuntimeError(
                f"unresolved attempt {work.name}, reconcile before continuing"
            )
        pending.append(job)
    with ThreadPoolExecutor(max_workers=2) as pool:
        for i in range(0, len(pending), 2):
            if time.monotonic() >= deadline:
                raise TimeoutError("no more submissions")
            futures = [pool.submit(infer, args, job) for job in pending[i : i + 2]]
            for f in futures:
                f.result()


if __name__ == "__main__":
    main()
