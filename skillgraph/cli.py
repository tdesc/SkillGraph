import argparse
import json
import sys
from pathlib import Path

import yaml

from .compiler import LIMIT, compile_skill, load_spec, load_yaml, read
from .draft import init
from .planner import build
from .runtime import endpoint_client

BUILTINS = Path(__file__).with_name("skills")


def locate(name):
    if Path(name).is_dir():
        return Path(name)
    if name in {p.name for p in BUILTINS.iterdir() if p.is_dir()}:
        return BUILTINS / name
    raise ValueError(f"unknown skill directory {name}")


def check(p):
    cases = load_yaml(read(p / "cases.yaml"))
    if not isinstance(cases, list) or not cases:
        raise ValueError("nonempty list of cases required")
    graph = compile_skill(p)
    results = []
    for case in cases:
        out = graph.invoke({"input": case["input"]})
        trace = [s["op"] for s in out["trace"]]
        actual = out["facts"].get("result")
        ok = (
            out["status"] == "ok"
            and actual == case["expected"]
            and trace == case["trace"]
        )
        results.append(dict(id=case["id"], passed=ok, trace=trace, actual=actual))
    return {"passed": all(r["passed"] for r in results), "cases": results}


def execute(args):
    if args.cmd == "list":
        return sorted(p.name for p in BUILTINS.iterdir() if p.is_dir())
    p = locate(args.skill)
    if args.cmd == "init":
        if args.legacy or args.ops or "```skillgraph" in read(p / "SKILL.md"):
            if args.plan_version == 3:
                raise ValueError("v3 requires the automatic Markdown importer")
            return init(p, args.endpoint, args.model, args.ops)
        spec = build(p, version=args.plan_version)
        return {
            "artifact": str(p / "skill.graph.yaml"),
            "version": spec["version"],
            "sections": len(spec["ir"]["sections"]),
            "repairs": spec["repairs"],
        }

    if args.cmd == "explain":
        return {
            "spec": load_spec(p),
            "meaning": "Reviewed YAML is executable. The digest checks source bytes only. Meaning, evidence and authority require human review.",
        }
    if args.cmd == "compile":
        if args.plan_version == 3 and not args.auto:
            raise ValueError("--plan-version 3 requires --auto for compile")
        if args.auto:
            build(p, version=args.plan_version)
        graph = compile_skill(p)
        return (
            graph.get_graph().draw_mermaid()
            if args.mermaid
            else graph.get_graph().to_json()
        )
    if args.cmd == "test":
        return check(p)
    if len(args.input) > LIMIT:
        raise ValueError("input too large")
    x = json.loads(args.input)
    if not isinstance(x, dict):
        raise ValueError("input must be a JSON object")
    if bool(args.endpoint) != bool(args.model):
        raise ValueError("use --endpoint together with --model")
    model = endpoint_client(args.endpoint, args.model) if args.endpoint else None
    return compile_skill(p, model=model, operation=args.operation).invoke({"input": x})


def main(argv=None):
    parser = argparse.ArgumentParser(prog="skillgraph")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    for cmd in ["init", "compile", "run", "explain", "test"]:
        p = sub.add_parser(cmd)
        p.add_argument("skill", help="bundled name or path to a directory")
        if cmd in ("compile", "init"):
            p.add_argument("--plan-version", choices=[2, 3], type=int, default=2)
        if cmd == "init":
            p.add_argument(
                "--legacy",
                action="store_true",
                help="Use the original generative YAML importer",
            )
            p.add_argument(
                "--endpoint",
                help="Explicit opt-in: send SKILL.md to this chat completions URL",
            )
            p.add_argument("--model")
            p.add_argument(
                "--ops",
                nargs="+",
                help="Limit draft operations to these registered names",
            )
        if cmd == "run":
            p.add_argument(
                "--operation",
                help="v3 native operation name or auto for local selection from the task",
            )
            p.add_argument(
                "--endpoint",
                help="Send selected instructions and input to this chat endpoint if needed",
            )
            p.add_argument("--model")
            p.add_argument("--input", required=True, help="JSON object")
        if cmd == "compile":
            p.add_argument(
                "--auto",
                action="store_true",
                help="Derive and persist a closed plan from Markdown",
            )
            p.add_argument("--mermaid", action="store_true")
    args = parser.parse_args(argv)
    try:
        result = execute(args)
        print(
            result
            if isinstance(result, str)
            else json.dumps(result, indent=2, ensure_ascii=False)
        )
        if isinstance(result, dict) and (
            result.get("passed") is False
            or result.get("status", "ok")
            in {"limit", "model_required", "invalid_response"}
        ):
            return 1
        return 0
    except (
        ValueError,
        TypeError,
        KeyError,
        IndexError,
        OSError,
        RecursionError,
        yaml.YAMLError,
    ) as exc:
        print(f"skillgraph: {exc}", file=sys.stderr)
        return 2
