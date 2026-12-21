"""Paired tool-routing benchmark on public synthetic inputs only."""

import argparse
import json
import random
import time
import urllib.request
from pathlib import Path

import yaml

from skillgraph.operators import OPS

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skillgraph/skills"
DEFAULT_MODEL = "mlx-community/Qwen2.5-7B-Instruct-4bit"
LABELS = {
    "ast-scanner": "found clear invalid",
    "operator-critic": "accepted blocked held",
    "silent-unwired": "changed inconclusive unwired",
    "hypothesis-driven-closed-loop": "adapter consumer preserved insufficient",
}


def ask(args, calls, prompt):
    payload = dict(
        model=args.model,
        temperature=0,
        max_tokens=20,
        messages=[{"role": "user", "content": prompt}],
    )
    req = urllib.request.Request(
        args.endpoint,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    start = time.monotonic()
    with urllib.request.urlopen(req, timeout=150) as r:
        out = json.load(r)
    raw = out["choices"][0]["message"]["content"]
    calls.append(
        dict(
            prompt=prompt,
            raw=raw,
            seconds=round(time.monotonic() - start, 3),
            usage=out.get("usage"),
            model=out.get("model"),
        )
    )
    return raw.strip().strip("`").strip().lower()


def trial(args, skill, case, arm):
    path = SKILLS / skill
    md = (path / "SKILL.md").read_text()
    spec = yaml.safe_load((path / "skill.graph.yaml").read_text())
    ops = sorted(set(n["op"] for n in spec["nodes"].values()))
    x = case["input"]
    calls = []
    history = []
    start = time.monotonic()
    status = "ok"

    def context():
        return (
            md
            + "\nInput JSON: "
            + json.dumps(x)
            + "\nCompleted calls in order (oldest first): "
            + json.dumps(history)
        )

    if arm == "text":
        facts = {}
        for _ in range(spec["max_steps"]):
            op = ask(
                args,
                calls,
                context()
                + "\nChoose the NEXT tool. Reply with exactly one tool name from: "
                + ", ".join(ops)
                + ". No explanation.",
            )
            if op not in ops:
                status = "invalid_tool"
                break
            try:
                event, delta = OPS[op].run(x, facts)
            except (KeyError, ValueError):
                status = "precondition"
                break
            facts.update(delta)
            history.append(
                {
                    "op": op,
                    "event": event,
                    "facts": {k: v for k, v in delta.items() if k != "result"},
                }
            )
            if op == "report":
                break
        else:
            status = "limit"
    else:
        from skillgraph.compiler import compile_skill

        out = compile_skill(path).invoke({"input": x})
        history = out["trace"]
        facts = out["facts"]
        status = out["status"]
    label = ask(
        args,
        calls,
        context()
        + "\nGive your final classification. Reply with exactly one label from: "
        + LABELS[skill]
        + ". No explanation.",
    )
    trace = [s["op"] for s in history]
    return dict(
        skill=skill,
        id=case["id"],
        arm=arm,
        status=status,
        history=history,
        label=label,
        tool_result=facts.get("result"),
        expected=case["expected"],
        trace_ok=status == "ok" and trace == case["trace"],
        answer_ok=label == case["expected"],
        calls=calls,
        seconds=round(time.monotonic() - start, 3),
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument(
        "--endpoint", default="http://localhost:7339/v1/chat/completions"
    )
    parser.add_argument("--arm", choices=["text", "graph", "both"], default="both")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    jobs = [
        (s, c)
        for s in LABELS
        for c in yaml.safe_load((SKILLS / s / "cases.yaml").read_text())
    ]
    random.Random(42).shuffle(jobs)
    with args.output.open("x") as f:
        for s, c in jobs:
            for a in ["text", "graph"] if args.arm == "both" else [args.arm]:
                row = trial(args, s, c, a)
                print(json.dumps(row), file=f, flush=True)
                print(
                    s,
                    c["id"],
                    a,
                    row["trace_ok"],
                    row["answer_ok"],
                    row["seconds"],
                    flush=True,
                )


if __name__ == "__main__":
    main()
