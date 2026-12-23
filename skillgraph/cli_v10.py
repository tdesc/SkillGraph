"""Read-only CLI. Credentials and feedback authority belong to the host."""

from pathlib import Path
from typing import Literal
from pydantic import Field
from . import v10, cli_v9
from .compiler import load_yaml, read
from .v4 import Strict
from .study import read as read_json


class Spec(Strict):
    version: Literal[10]
    items: list[v10.Request] = Field(min_length=1, max_length=256)
    limits: v10.Limits = Field(default_factory=v10.Limits)


def register(sub):
    p = sub.add_parser("v10", help="Choose a bounded model route. Offline by default.")
    p.add_argument("mission", type=Path)
    p.add_argument("--mode", choices=v10.MODES, default="adaptive")
    p.add_argument(
        "--endpoint",
        help="Trusted chat-completions endpoint for the requested profiles",
    )
    p.add_argument("--memory", type=Path)
    p.add_argument(
        "--explore",
        choices=list(v10.PROFILES),
        help="Force a profile on an adaptive exploration batch",
    )
    q = sub.add_parser(
        "v10-learn", help="Apply trusted reference choices to an adaptive run"
    )
    q.add_argument("run", type=Path)
    q.add_argument("verified", type=Path)
    q.add_argument("--memory", type=Path)
    q.add_argument("--out", type=Path, required=True)


def run(args):
    memory = (
        v10.Memory.model_validate_json(args.memory.read_bytes())
        if args.memory
        else v10.Memory()
    )
    if args.cmd == "v10-learn":
        result = read_json(args.run)
        verified = read_json(args.verified)
        if (
            not isinstance(result, dict)
            or result.get("version") != 10
            or not isinstance(verified, dict)
            or not verified
        ):
            raise ValueError(
                "expected a v10 result and nonempty verified ID-to-choice map"
            )
        memory.observe(result, verified)
        validated = v10.Memory.model_validate_json(memory.model_dump_json())
        with args.out.open("x", encoding="utf-8") as file:
            file.write(validated.model_dump_json(indent=2) + "\n")
        return dict(status="ok", updated=len(verified))
    spec = Spec.model_validate(load_yaml(read(args.mission)))

    def invoke(profile, batch):
        model, effort = v10.PROFILES[profile]
        return cli_v9.call(args.endpoint, model, batch, effort)

    limits = (
        spec.limits
        if args.endpoint
        else spec.limits.model_copy(update={"max_calls": 0})
    )
    result = v10.route(
        spec.items,
        invoke,
        mode=args.mode,
        memory=memory,
        explore=args.explore,
        limits=limits,
    )
    result["status"] = (
        "partial"
        if any(r["status"] == "held" for r in result["results"].values())
        else "ok"
    )
    return result
