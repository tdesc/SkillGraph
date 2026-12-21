"""Exploratory follow-up. Same items and prompts, one item per request."""

import argparse
import json
from pathlib import Path
import time

from .run import (
    BUILTINS,
    HERE,
    NAMES,
    PLAN,
    compile_skill,
    digest,
    local,
    remote,
    trial,
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--weak", type=Path)
    source.add_argument("--strong-endpoint")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    items = json.loads((HERE / "tasks.json").read_text())
    if any(set(t) != {"id", "question", "data"} for t in items):
        raise ValueError("Unexpected fields")
    graphs = (
        {name: compile_skill(BUILTINS / name) for name in NAMES[1:]}
        if args.weak
        else {}
    )
    complete = local(args.weak) if args.weak else remote(args.strong_endpoint)
    for i, item in enumerate(items):
        order = "ABCDE" if args.weak else "S"
        shift = i % len(order)
        for arm in order[shift:] + order[:shift]:
            path = args.out / f"{arm}-{i}.json"
            if path.exists():
                raise FileExistsError(path)
            calls = []

            def call(stage, text):
                seed = (
                    PLAN["seed"] + i * 10 + ["route", "answer", "feedback"].index(stage)
                )
                before = time.monotonic()
                raw, inputs, outputs = complete(text, seed)
                calls.append(
                    dict(
                        stage=stage,
                        prompt_sha256=digest(text),
                        response_sha256=digest(raw),
                        input_tokens=inputs,
                        output_tokens=outputs,
                        seconds=round(time.monotonic() - before, 3),
                    )
                )
                return raw

            row = trial(arm, [item], call, graphs)[0]
            with path.open("x") as f:
                json.dump(dict(arm=arm, index=i, calls=calls, row=row), f)
            print(i, arm, len(calls), flush=True)


if __name__ == "__main__":
    main()
