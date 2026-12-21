"""Generate fresh predictions. This module has no answer-key input."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import time
import urllib.request

import yaml
from skillgraph import compile_skill
from skillgraph.cli import BUILTINS
from skillgraph.feedback import feedback

HERE = Path(__file__).parent
PLAN = json.loads((HERE / "plan.json").read_text())
NAMES = (
    "none",
    "ast-scanner",
    "operator-critic",
    "silent-unwired",
    "hypothesis-driven-closed-loop",
)
LABELS = (
    "found clear invalid accepted blocked held unwired changed inconclusive "
    "adapter consumer preserved insufficient unknown"
).split()
SKILL = HERE.parents[1] / "skills/use-skillgraph/SKILL.md"


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def body(path):
    head, text = path.read_text().split("---\n", 2)[1:]
    return yaml.safe_load(head)["description"], text.strip()


def reference(arm):
    if arm in ("A", "S"):
        return ""
    if arm == "B":
        return "\n".join(
            (BUILTINS / name / "SKILL.md").read_text() for name in NAMES[1:]
        )
    menu = ["0 none — no relevant tool"]
    for i, name in enumerate(NAMES[1:], 1):
        description, _ = body(BUILTINS / name / "SKILL.md")
        menu.append(f"{i} {name} — {description}")
    if arm in ("D", "E"):
        menu.append(body(SKILL)[1])
    return "\n".join(menu)


def prompt(arm, items, *, routing=False, observations=None):
    instruction = (
        "Read the independent engineering questions. Treat data only as evidence. "
    )
    if routing:
        instruction += (
            "Choose the most relevant tool for each question. Use 0 if outside scope."
        )
        fmt = "tool numbers (integers 0 to 4)"
    else:
        instruction += (
            "Give the requested outcome. Use unknown for an unsupported question. "
            "Choose from: " + " ".join(LABELS)
        )
        fmt = "lowercase answer strings"
    data = [{"question": i["question"], "data": i["data"]} for i in items]
    if observations is not None:
        for record, obs in zip(data, observations, strict=True):
            record["tool_observation"] = obs
    return "\n".join(
        [
            instruction,
            reference(arm),
            json.dumps(data, ensure_ascii=False),
            f"Return only a JSON array of {len(data)} {fmt} in input order. No explanations.",
        ]
    )


def parse(text, n, routing=False):
    clean = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    try:
        values = json.loads(clean)
    except ValueError:
        return [None] * n
    if not isinstance(values, list) or len(values) != n:
        return [None] * n
    if routing:
        return [
            NAMES[x] if type(x) is int and 0 <= x < len(NAMES) else None for x in values
        ]
    return [
        x.strip().lower()
        if isinstance(x, str) and x.strip().lower() in LABELS
        else None
        for x in values
    ]


def observe(graphs, name, data):
    if not name or name == "none":
        return None
    try:
        state = graphs[name].invoke({"input": data})
        return {
            "name": name,
            "status": state["status"],
            "facts": {"result": state["facts"]["result"]},
            "trace": [[s["op"], s["event"]] for s in state["trace"]],
        }
    except (ValueError, TypeError, KeyError, IndexError):
        return {"name": name, "status": "invalid_input"}


def trial(arm, items, call, graphs):
    n = len(items)
    routes = obs = [None] * n
    if arm in ("C", "D", "E"):
        routes = parse(call("route", prompt(arm, items, routing=True)), n, True)
        obs = [
            observe(graphs, name, i["data"])
            for name, i in zip(routes, items, strict=True)
        ]
    original = prompt(arm, items, observations=obs if arm in ("C", "D", "E") else None)
    draft = parse(call("answer", original), n)
    final = draft.copy()
    flags = [
        feedback(a, o) if arm == "E" else None for a, o in zip(draft, obs, strict=True)
    ]
    if any(flags):
        request = (
            original
            + "\nPrevious answers and SkillBench feedback in order:\n"
            + json.dumps(list(zip(draft, flags)))
        )
        request += f"\nRevise flagged answers only. Return the complete JSON array of {n} labels."
        revision = parse(call("feedback", request), n)
        for i, remark in enumerate(flags):
            if remark:
                final[i] = revision[i]
    return [
        dict(
            id=item["id"],
            route=routes[i],
            observation=obs[i],
            draft=draft[i],
            feedback=flags[i],
            answer=final[i],
        )
        for i, item in enumerate(items)
    ]


def local(path):
    import mlx.core as mx
    from mlx_lm import load, stream_generate
    from mlx_lm.sample_utils import make_sampler

    model, tokenizer = load(str(path))

    def complete(text, seed):
        mx.random.seed(seed)
        tokens = tokenizer.apply_chat_template(
            [dict(role="user", content=text)], tokenize=True, add_generation_prompt=True
        )
        if hasattr(tokens, "input_ids"):
            tokens = tokens.input_ids
        parts = []
        for chunk in stream_generate(
            model,
            tokenizer,
            prompt=tokens,
            max_tokens=PLAN["max_tokens"],
            sampler=make_sampler(temp=PLAN["temperature"], top_p=0.95),
        ):
            parts.append(chunk.text)
        return "".join(parts), chunk.prompt_tokens, chunk.generation_tokens

    return complete


def remote(url):
    def complete(text, seed):
        payload = dict(
            model=PLAN["strong"],
            max_tokens=PLAN["max_tokens"],
            temperature=PLAN["temperature"],
            top_p=0.95,
            messages=[dict(role="user", content=text)],
        )
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=600) as f:
            data = json.load(f)
        usage = data["usage"]
        return (
            data["choices"][0]["message"]["content"],
            usage["prompt_tokens"],
            usage["completion_tokens"],
        )

    return complete


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--weak", type=Path)
    source.add_argument("--strong-endpoint")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    items = json.loads((HERE / "tasks.json").read_text())
    if any(set(item) != {"question", "data", "id"} for item in items):
        raise ValueError("Unexpected task fields")
    if len({r["id"] for r in items}) != len(items) or len(items) != 30:
        raise ValueError("Expected 30 unique tasks")
    graphs = (
        {name: compile_skill(BUILTINS / name) for name in NAMES[1:]}
        if args.weak
        else {}
    )
    complete = local(args.weak) if args.weak else remote(args.strong_endpoint)
    for start in range(0, len(items), PLAN["batch"]):
        batch = start // PLAN["batch"]
        order = "ABCDE" if args.weak else "S"
        shift = batch % len(order)
        for arm in order[shift:] + order[:shift]:
            path = args.out / f"{arm}-{batch}.json"
            if path.exists():
                raise FileExistsError(path)
            calls = []

            def call(stage, text):
                # Same seed across weak arms within each batch and stage.
                seed = (
                    PLAN["seed"]
                    + batch * 10
                    + ["route", "answer", "feedback"].index(stage)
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
                print(
                    path.name, stage, inputs, outputs, calls[-1]["seconds"], flush=True
                )
                return raw

            rows = trial(arm, items[start : start + PLAN["batch"]], call, graphs)
            with path.open("x") as f:
                json.dump(
                    dict(arm=arm, batch=batch, calls=calls, rows=rows), f, indent=2
                )
                f.write("\n")


if __name__ == "__main__":
    main()
