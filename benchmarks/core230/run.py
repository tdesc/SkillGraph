"""Fresh inference only. Inputs are the public procedures, plan and unlabeled tasks."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import string
import time
import urllib.request

from skillgraph import core
from skillgraph.feedback import feedback

HERE = Path(__file__).parent
PLAN = json.loads((HERE / "plan.json").read_text())
NAMES = [name.split("/")[1] for name in core.names()]
TOOLS = NAMES + ["no-tool"]
LETTERS = string.ascii_uppercase
GUIDE = """Choose by the question and observed fields. Check what the procedure can establish.
If answering requires an unobserved fact, choose no-tool and report unsupported even when the fields fit.
Never claim an external action. For a relevant successful check, use facts.result exactly.
An ok status only means execution succeeded."""
FORMAT = "Respond with the single uppercase letter of your choice. No explanation."


def encode(value):
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )


def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()


def read_tasks():
    return json.loads((HERE / "tasks.json").read_text())


def letters(values):
    return "\n".join(f"{letter} {v}" for letter, v in zip(LETTERS, values))


def parse(raw, choices):
    match = re.match(r"^\s*([A-Z])(?=\W|$)", raw)
    if match and match[1] in LETTERS[: len(choices)]:
        return choices[LETTERS.index(match[1])]
    return None


class Trial:
    def __init__(self):
        self.graphs = {n: core.compile_core("core/" + n) for n in NAMES}
        self.text = {
            n: (core.locate("core/" + n) / "SKILL.md").read_text() for n in NAMES
        }
        fields = {
            n: list(core.describe("core/" + n)["schema"]["properties"]) for n in NAMES
        }
        self.menu = letters(
            [n + "(" + ",".join(fields[n]) + ")" for n in NAMES] + ["no-tool"]
        )

    def observe(self, route, data):
        if route not in self.graphs:
            return {"status": "abstained" if route == "no-tool" else "invalid_route"}
        try:
            state = self.graphs[route].invoke({"input": data})
        except ValueError:
            return {"status": "invalid_input"}
        return {
            "status": state["status"],
            "facts": {"result": state["facts"]["result"]},
            "trace": [s["op"] for s in state["trace"]],
        }

    def run(self, arm, task, call):
        if arm not in PLAN["arms"]:
            raise ValueError("unknown arm")
        choices = task["options"]
        question = task["question"] + "\nRecord: " + encode(task["data"])
        guide = GUIDE + "\n" if arm in ("D", "E", "F") else ""
        context = guide
        route = observation = draft = flag = None
        if arm not in ("A", "S"):
            prompt = (
                guide
                + "Pick one relevant tool or no-tool. The menu shows required fields.\n"
                + self.menu
                + "\n"
                + question
                + "\n"
                + FORMAT
            )
            route = parse(call("route", prompt), TOOLS)
            if arm == "B":
                context += self.text.get(route, "No procedure selected.") + "\n"
            else:
                observation = self.observe(route, task["data"])
                context += (
                    "Tool: "
                    + encode(route)
                    + "\nObservation: "
                    + encode(observation)
                    + "\n"
                )
        if arm == "F":
            answer = (
                "unsupported"
                if route == "no-tool"
                else observation["facts"]["result"]
                if observation["status"] == "ok"
                else None
            )
        else:
            prompt = (
                context
                + "Classify this case. Select unsupported if the requested fact cannot be inferred.\n"
                + question
                + "\nOptions:\n"
                + letters(choices)
                + "\n"
                + FORMAT
            )
            draft = answer = parse(call("answer", prompt), choices)
            if arm == "E":
                flag = feedback(draft, observation)
                if flag:
                    revision = (
                        prompt
                        + "\nPrevious label: "
                        + encode(draft)
                        + "\nFeedback: "
                        + flag
                        + "\n"
                        + FORMAT
                    )
                    answer = parse(call("revision", revision), choices)
        return dict(
            id=task["id"],
            arm=arm,
            route=route,
            observation=observation,
            draft=draft,
            feedback=flag,
            answer=answer,
        )


def local(path):
    import mlx.core as mx
    from mlx_lm import load, stream_generate
    from mlx_lm.sample_utils import make_sampler

    model, tok = load(str(path))
    sampler = make_sampler(temp=PLAN["temperature"], top_p=PLAN["top_p"])

    def generate(text, seed):
        mx.random.seed(seed)
        tokens = tok.apply_chat_template(
            [dict(role="user", content=text)], tokenize=True, add_generation_prompt=True
        )
        ids = getattr(tokens, "input_ids", tokens)
        chunks = list(
            stream_generate(
                model, tok, prompt=ids, max_tokens=PLAN["max_tokens"], sampler=sampler
            )
        )
        return (
            "".join(x.text for x in chunks),
            chunks[-1].prompt_tokens,
            chunks[-1].generation_tokens,
        )

    return generate


def remote(url):
    def generate(text, seed):
        payload = dict(
            model=PLAN["strong"],
            max_tokens=PLAN["max_tokens"],
            temperature=PLAN["temperature"],
            top_p=PLAN["top_p"],
            messages=[dict(role="user", content=text)],
        )
        req = urllib.request.Request(
            url,
            data=encode(payload).encode(),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=240) as r:
            data = json.load(r)
        if data["model"] != PLAN["strong"]:
            raise ValueError("unexpected served model")
        return (
            data["choices"][0]["message"]["content"],
            data["usage"]["prompt_tokens"],
            data["usage"]["completion_tokens"],
        )

    return generate


def seed_for(task, arm, stage):
    return int(digest(f"{PLAN['seed']}/{task['id']}/{arm}/{stage}")[:8], 16)


def measure(trial, arm, task, generate):
    calls = []

    def call(stage, text):
        seed = seed_for(task, arm, stage)
        start = time.time_ns()
        raw, n_in, n_out = generate(text, seed)
        end = time.time_ns()
        calls.append(
            dict(
                stage=stage,
                prompt_sha256=digest(text),
                raw=raw,
                started_ns=start,
                ended_ns=end,
                input_tokens=n_in,
                output_tokens=n_out,
                seed=None if arm == "S" else seed,
            )
        )
        return raw

    t = time.perf_counter_ns()
    record = trial.run(arm, task, call)
    record.update(calls=calls, elapsed_ns=time.perf_counter_ns() - t)
    return record


def order(i):
    arms = "ABCDEF"
    return arms[i % 6 :] + arms[: i % 6]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--weak", type=Path)
    source.add_argument("--strong-endpoint")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument(
        "--resume", action="store_true", help="Only for the same interrupted frozen run"
    )
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=args.resume)
    trial = Trial()
    generate = local(args.weak) if args.weak else remote(args.strong_endpoint)
    for i, task in enumerate(read_tasks()):
        for arm in order(i) if args.weak else "S":
            path = args.out / f"{task['id']}-{arm}.json"
            if args.resume and path.exists():
                continue
            row = measure(trial, arm, task, generate)
            with path.with_suffix(".tmp").open("w") as f:
                f.write(encode(row) + "\n")
            path.with_suffix(".tmp").replace(path)
        print(i + 1, time.strftime("%H:%M:%S"), flush=True)


if __name__ == "__main__":
    main()
