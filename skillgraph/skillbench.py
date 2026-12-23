"""SkillBench CLI for offline probes and pinned, independent verification."""

import argparse
import hashlib
import json
from pathlib import Path
import tempfile

from . import build, compile_skill
from .bench import submit
from .feedback import feedback
from .skillsbench import PROFILES, check_outputs, image, manifest, oracle, verify
from .runtime import endpoint_client, response, unpack

ARMS = ("none", "text", "v2", "v3")
MODEL = "mlx-community/Qwen2.5-7B-Instruct-4bit"
LOCAL = "http://127.0.0.1:7339/v1/chat/completions"


def checked(task):
    pins = json.loads(Path(__file__).with_name("external_tasks.json").read_text())
    if task.name not in PROFILES:
        raise ValueError("No reviewed execution profile for this task")
    for p in (
        task,
        task / "task.md",
        task / "environment",
        task / "oracle",
        task / "verifier",
    ):
        if p.is_symlink():
            raise ValueError("Symlink in external task")
    fingerprint = hashlib.sha256(
        json.dumps(manifest(task), sort_keys=True).encode()
    ).hexdigest()
    if pins[task.name] != fingerprint:
        raise ValueError("Task files do not match the reviewed SkillsBench revision")
    return fingerprint


def evaluate(task, out, order, model=MODEL, endpoint=LOCAL):
    """No replay. Build one image, generate all arms, then reveal rewards."""
    pin = checked(task)
    if sorted(order) != sorted(ARMS):
        raise ValueError("Each arm must appear exactly once")
    out.mkdir(parents=True, exist_ok=False)
    identifier = image(task)
    for arm in order:
        submit(task, arm, out / arm, model, endpoint)
    checked(task)
    return score(task, out, identifier, order, pin)


def score(task, out, identifier, order, pin):
    if checked(task) != pin:
        raise ValueError("Input changed")
    control = oracle(task, identifier)
    if (
        control["reward"] != 1
        or control["exit"] != 0
        or control["passed"] != control["tests"]
    ):
        raise RuntimeError("Reference solution failed, results invalid")
    empty = check_outputs(
        task,
        identifier,
        PROFILES[task.name][2],
        {"task": task.name, "arm": "empty"},
        {"files": {}, "exit": None},
    )
    if empty["reward"] != 0 or empty["tests"] != control["tests"]:
        raise RuntimeError("Empty submission was not rejected by the same verifier")
    rows = []
    for arm in order:
        result = verify(task, out / arm, identifier)
        if result["arm"] != arm or result["tests"] != control["tests"]:
            raise ValueError("Mismatched arm")
        rows.append(result)
    report = dict(task_sha256=pin, control=control, empty=empty, rows=rows)
    with (out / "report.json").open("x") as f:
        json.dump(report, f, indent=2)
    return report


def local(text, payload=None, client=None):
    results = {}
    if payload is not None:
        batch, task, choices = unpack(payload)
        if not task:
            raise ValueError("A task and batch are required")
        for arm, ref in (("none", ""), ("text", text)):
            if not client:
                results[arm] = {"status": "model_required"}
                continue
            raw = client(
                "Answer the batch in order as a JSON array of strings. Reference only.\n"
                + ref
                + "\n"
                + json.dumps(payload)
            )
            try:
                results[arm] = dict(
                    status="ok", answers=response(raw, len(batch), choices)
                )
            except ValueError:
                results[arm] = dict(status="invalid_response")
    for v in (2, 3):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "SKILL.md").write_text(text)
            arm = f"v{v}"
            try:
                spec = build(folder, version=v)
                graph = compile_skill(
                    folder, operation="auto" if v == 3 else None, model=client
                )
            except ValueError as exc:
                results[arm] = dict(compiled=False, reason=str(exc))
                continue
            results[arm] = dict(
                compiled=True, bindings=[b["kind"] for b in spec["ir"]["bindings"]]
            )
            if payload is not None:
                state = graph.invoke({"input": payload})
                results[arm].update(
                    status=state["status"],
                    answers=state["facts"]["result"],
                    via=[row.get("via") for row in state["facts"]["evidence"]],
                )
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("demo")
    for name, help_text in (
        ("v9", "Compare Token Governor cost and matched effort"),
        ("v11", "Price splits and paired escalation outcomes"),
        ("v10", "Replay adaptive model routing and compare seven policies"),
        ("transfer", "Score or replay anonymized PR review routes"),
        (
            "v8",
            "Score or replay checked revisions and independent filing confirmations",
        ),
        ("v7", "Recompute the drift study or replay its graph trajectories"),
    ):
        p = commands.add_parser(name, help=help_text)
        p.add_argument("study", type=Path)
        p.add_argument("--details", type=Path)
        p.add_argument(
            "--replay", action="store_true", help="Run every graph arm again"
        )
        p.set_defaults(calls=None)
    p = commands.add_parser(
        "v6", help="Reconstruct paired train, transfer and distribution shift results"
    )
    p.add_argument("study", type=Path)
    p.add_argument("--details", type=Path)
    p.set_defaults(calls=None)
    p = commands.add_parser(
        "v5",
        help="Recompute execution guarantees, decisions and readback from a paired study",
    )
    p.add_argument("study", type=Path)
    p.add_argument("--calls", type=Path)
    p.add_argument("--details", type=Path)
    p = commands.add_parser(
        "v4", help="Audit and score the paired Core and composition study offline"
    )
    p.add_argument("study", type=Path)
    p.add_argument("--calls", type=Path, help="Override the JSONL call ledger")
    p.add_argument(
        "--details", type=Path, help="Write all paired decisions to a new JSONL file"
    )
    p = commands.add_parser(
        "tokens", help="Count observed token usage in a v4 call ledger"
    )
    p.add_argument("calls", type=Path)
    p = commands.add_parser(
        "feedback", help="Compare a reported label with a saved graph state"
    )
    p.add_argument("state", type=Path)
    p.add_argument("answer")
    from . import cli_v8

    cli_v8.register(p)
    commands.add_parser("check").add_argument("source", type=Path)
    p = commands.add_parser("compare")
    p.add_argument("source", type=Path)
    p.add_argument("input", type=Path)
    p.add_argument(
        "--mlx", action="store_true", help="Send task and source to local MLX"
    )
    commands.add_parser("skillsbench", help="Offline compatibility scan").add_argument(
        "source", type=Path
    )
    p = commands.add_parser(
        "run", help="Build a reviewed Docker task and run all four arms"
    )
    p.add_argument("task", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--order", choices=ARMS, nargs=4, default=ARMS)
    p.add_argument("--model", default=MODEL)
    p.add_argument("--endpoint", default=LOCAL)
    args = parser.parse_args()
    if args.action in (
        "v4",
        "v5",
        "v6",
        "v7",
        "v8",
        "v9",
        "v10",
        "v11",
        "transfer",
        "tokens",
    ):
        from . import study

        try:
            if args.action == "tokens":
                result = study.usage(study.ledger(args.calls).values())
            else:
                from . import (
                    study_v5,
                    study_v6,
                    study_v7,
                    study_v8,
                    study_v9,
                    study_v10,
                    study_v11,
                    transfer_analysis,
                )

                scorer = {
                    "v4": study,
                    "v5": study_v5,
                    "v6": study_v6,
                    "v7": study_v7,
                    "v8": study_v8,
                    "v9": study_v9,
                    "v10": study_v10,
                    "v11": study_v11,
                    "transfer": transfer_analysis,
                }[args.action]
                result, rows = scorer.score(
                    args.study,
                    args.replay
                    if args.action in ("v7", "v8", "v9", "v10", "v11", "transfer")
                    else args.calls,
                )
                if args.details:
                    with args.details.open("x", encoding="utf-8") as out:
                        for row in rows:
                            out.write(study.encode(row) + "\n")
        except (ValueError, TypeError, KeyError, OSError) as exc:
            parser.error(str(exc))
    elif args.action == "feedback":
        state = json.loads(args.state.read_text())
        if not isinstance(state, dict) or not isinstance(state.get("facts", {}), dict):
            parser.error("Expected a JSON graph state")
        if (
            args.endpoint
            or args.model
            or ("facts" not in state and "decision" in state)
        ):
            try:
                result = cli_v8.correct(args, state)
            except ValueError as exc:
                parser.error(str(exc))
        else:
            message = feedback(args.answer, state)
            result = dict(consistent=message is None, feedback=message)
    elif args.action == "run":
        result = evaluate(args.task, args.out, args.order, args.model, args.endpoint)
    elif args.action == "demo":
        result = {
            q: local(
                "Compute elapsed time from queued to ready.",
                dict(
                    task=q, batch=[dict(queued="09:17", ready="10:00", ticket="K-14")]
                ),
            )
            for q in ["How many minutes elapsed?", "Return the ticket identifier."]
        }
    elif args.action == "skillsbench":
        root = args.source.resolve()
        result = {}
        for path in sorted(root.glob("tasks/*/environment/skills/*/SKILL.md")):
            if not path.resolve().is_relative_to(root):
                parser.error("Skill outside source tree")
            result[str(path.relative_to(root))] = local(path.read_text())
        if not result:
            parser.error("No SkillsBench skills found")
    else:
        path = args.source / "SKILL.md" if args.source.is_dir() else args.source
        payload = (
            json.loads(args.input.read_text()) if args.action == "compare" else None
        )
        client = (
            endpoint_client(LOCAL, MODEL, max_tokens=96)
            if getattr(args, "mlx", False)
            else None
        )
        result = local(path.read_text(), payload, client)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
