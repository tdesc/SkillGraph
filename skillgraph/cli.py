import argparse
import json
import sys
from pathlib import Path

import yaml

from .compiler import LIMIT, compile_skill, load_spec, load_yaml, read
from . import compose_cli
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
    spec = load_spec(p)
    if spec["version"] == 3:
        from . import core

        for binding in spec["ir"]["bindings"]:
            if binding["kind"].startswith("core/"):
                return core.test(binding["kind"], folder=p)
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
    if args.cmd in ("v11", "v11-learn"):
        from . import cli_v11

        return cli_v11.run(args)
    if args.cmd in ("v10", "v10-learn"):
        from . import cli_v10

        return cli_v10.run(args)
    if args.cmd == "v9":
        from . import cli_v9

        return cli_v9.run(args)
    if args.cmd == "v8":
        from . import cli_v8

        return cli_v8.run(args)
    if args.cmd in ("v6", "v7"):
        from . import v6, v7, local_planner

        engine = v7 if args.cmd == "v7" else v6
        data = load_yaml(read(args.mission))
        memory = (
            engine.Memory.model_validate_json(args.memory.read_bytes())
            if args.memory
            else engine.Memory()
        )

        def planner(packet):
            return (
                data["proposal"]
                if "proposal" in data
                else local_planner.propose(packet)
            )

        if args.cmd == "v7" and args.choose_only:
            if "observations" in data or args.learn_to:
                raise ValueError(
                    "selection only accepts a mission and optional proposal"
                )
            return v7.preview(data["mission"], planner, memory=memory)
        result = engine.execute(
            data["mission"],
            planner,
            lambda name: data["observations"][name],
            memory=memory,
            learn=args.learn_to is not None,
        )
        if args.learn_to and result["status"] != "blocked":
            with args.learn_to.open("x", encoding="utf-8") as file:
                file.write(memory.model_dump_json(indent=2) + "\n")
        return result

    if args.cmd == "v5":
        from . import v5

        return v5.execute(
            load_yaml(read(args.contract)),
            load_yaml(read(args.records)),
            mode=args.mode,
        )

    if args.cmd in ("route", "compose", "adaptive"):
        return compose_cli.run(args)
    if args.cmd == "list":
        from .core import names, catalog

        if args.core:
            return catalog()

        examples = sorted(p.name for p in BUILTINS.iterdir() if p.is_dir())
        return examples + names()
    if args.cmd == "install":
        from . import core

        return core.install(
            core.names() if args.skill == ["core"] else args.skill, args.dest
        )
    if args.cmd == "test" and args.skill == "core":
        from . import core

        checks = [core.test(n) for n in core.names()]
        return dict(
            passed=all(c["passed"] for c in checks),
            skill_count=len(checks),
            case_count=sum(len(c["cases"]) for c in checks),
            skills=checks,
        )
    bundled = args.skill.startswith("core/")
    if bundled:
        from . import core

        p = core.locate(args.skill)
        if args.cmd == "init" or (args.cmd == "compile" and args.auto):
            raise ValueError("export the bundled check before rebuilding")
        if args.cmd == "test":
            return core.test(args.skill)
        if args.cmd == "explain":
            return dict(**core.describe(args.skill), spec=load_spec(p))
    else:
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
    if bundled:
        if args.operation or args.endpoint or args.model:
            raise ValueError(
                "core names select a local check and accept no model or operation override"
            )
        return core.compile_core(args.skill).invoke({"input": x})
    if bool(args.endpoint) != bool(args.model):
        raise ValueError("use --endpoint together with --model")
    model = endpoint_client(args.endpoint, args.model) if args.endpoint else None
    out = compile_skill(p, model=model, operation=args.operation).invoke({"input": x})
    if out.get("status") == "model_required" and args.operation is None:
        for binding in load_spec(p)["ir"]["bindings"]:
            if binding["kind"].startswith("core/"):
                out["hint"] = (
                    f"For a local check on this folder add --operation {binding['kind']}"
                )
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(prog="skillgraph")
    sub = parser.add_subparsers(dest="cmd", required=True)
    compose_cli.register(sub)
    from . import cli_v10, cli_v11

    cli_v10.register(sub)
    cli_v11.register(sub)
    p = sub.add_parser("v9", help="Run local Core checks and bounded semantic batches")
    p.add_argument("mission", type=Path)
    p.add_argument(
        "--endpoint",
        help="Send only semantic questions and choices to a trusted chat-completions endpoint",
    )
    p.add_argument("--model")
    for version in ("v6", "v7", "v8"):
        p = sub.add_parser(
            version, help="Synthesize read-only probes with optional local feedback"
        )
        p.add_argument("mission", type=Path)
        p.add_argument("--memory", type=Path, help="Load a trusted prior JSON snapshot")
        p.add_argument(
            "--learn-to", type=Path, help="Write the next snapshot to a new file"
        )
        if version == "v8":
            from . import cli_v8

            cli_v8.register(p)
        if version in ("v7", "v8"):
            p.add_argument(
                "--choose-only",
                action="store_true",
                help="Choose a probe without seeing any observations",
            )
    p = sub.add_parser(
        "v5", help="Run mandatory checks only. Effects require an explicit Python host."
    )
    p.add_argument("contract", type=Path)
    p.add_argument("records", type=Path)
    p.add_argument("--mode", choices=["graph", "adaptive"], default="graph")
    sub.add_parser("list").add_argument(
        "--core", action="store_true", help="List Engineering Core descriptions"
    )
    install = sub.add_parser(
        "install", help="Export core or selected core/NAME folders"
    )
    install.add_argument("skill", nargs="+")
    install.add_argument(
        "--dest", required=True, help="Parent directory for new skill folders"
    )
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
            in {
                "abstained",
                "inconclusive",
                "limit",
                "blocked",
                "unknown",
                "model_required",
                "invalid_response",
                "partial",
                "conflict",
                "failed",
                "unsupported",
            }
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
