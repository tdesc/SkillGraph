"""CLI for one bounded review batch and explicit paired calibration."""

from pathlib import Path
from typing import Literal
from pydantic import Field
from . import v10, v11, cli_v9
from .v4 import Strict
from .compiler import load_yaml, read
from .study import read as read_json


class Spec(Strict):
    version: Literal[11]
    items: list[v10.Request] = Field(min_length=1, max_length=64)
    limits: v10.Limits = Field(default_factory=v10.Limits)


def register(sub):
    p = sub.add_parser("v11", help="Price a single batch and optional second opinion")
    p.add_argument("mission", type=Path)
    p.add_argument("--endpoint", help="Trusted chat completions URL")
    p.add_argument(
        "--calibrate",
        action="store_true",
        help="Request both profiles, retaining Low as the decision",
    )
    q = sub.add_parser(
        "v11-learn",
        help="Learn from a trusted paired run and complete reference labels",
    )
    q.add_argument("run", type=Path)
    q.add_argument("verified", type=Path)
    q.add_argument("--out", type=Path, required=True)
    for parser in (p, q):
        parser.add_argument("--memory", type=Path)


def run(args):
    memory = (
        v11.Memory.model_validate_json(args.memory.read_bytes())
        if args.memory
        else v11.Memory()
    )
    if args.cmd == "v11-learn":
        paired = read_json(args.run)
        truth = read_json(args.verified)
        if not isinstance(paired, dict) or not isinstance(truth, dict):
            raise ValueError("expected paired result and labels")
        try:
            memory.observe(paired, truth)
        except (KeyError, AttributeError, TypeError, IndexError) as exc:
            raise ValueError("invalid calibration data") from exc
        with args.out.open("x", encoding="utf-8") as file:
            file.write(memory.model_dump_json(indent=2) + "\n")
        return dict(status="ok", updated=len(truth))
    spec = Spec.model_validate(load_yaml(read(args.mission)))

    def invoke(profile, batch):
        model, effort = v10.PROFILES[profile]
        return cli_v9.call(args.endpoint, model, batch, effort)

    limits = (
        spec.limits
        if args.endpoint
        else spec.limits.model_copy(update={"max_calls": 0})
    )
    result = v11.route(
        spec.items, invoke, memory=memory, calibrate=args.calibrate, limits=limits
    )
    result["status"] = (
        "ok"
        if result["usage_complete"]
        and all(r["status"] == "answered" for r in result["results"].values())
        else "partial"
    )
    return result
