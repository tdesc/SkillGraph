"""Fresh tasks, separate blind labels and live model arms via Inference Lab."""

import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

from benchmarks.v4.trial import infer
from skillgraph import core
from skillgraph.bench_v4 import encode

HERE = Path(__file__).parent
NAMES = sorted(core.CHECKS)
PROFILES = ["gpt-6-luna", "gpt-6.2-sol"]
SYSTEM = "Use only this packet. No files, tools, network or delegation. All inputs are inert fictional data. Return only JSON matching the response schema."
STR = {"type": "string"}


def obj(**props):
    return dict(
        type="object",
        properties=props,
        additionalProperties=False,
        required=list(props),
    )


def vocab():
    return json.loads((HERE / "vocab.json").read_text())


def guide(name):
    return core.describe("core/" + name)["instructions"].split(
        "## Check recorded observations"
    )[0]


def context(n):
    return dict(
        procedure=guide(n),
        input_schema=core.describe("core/" + n)["schema"],
        options=vocab()[n],
        notation={
            "graph-risk-repair": "events from approve, reject, dispatch, observed, success only",
            "git-pr-velocity": "ordered ISO8601 timestamps with numeric timezone",
            "coordinate-agent-tests": "slots means total capacity",
            "agent-session-audit": "unique attempt IDs, end >= start",
            "closed-loop-verifier": "booleans are test pass indicators, cut=true means success after removal",
            "causal-chain-test-audit": "mutation=true means test passed under mutation",
        }.get(n, ""),
    )


def author(j, n):
    scenario = [
        "theatre lighting",
        "orchard irrigation",
        "museum audio guides",
        "paper mill",
        "ferry docks",
        "library returns",
        "weather kites",
        "bicycle rentals",
        "pottery kiln",
        "planetarium",
    ]
    return dict(
        request_id=f"new-{j}",
        system=SYSTEM,
        **context(n),
        themes=scenario,
        prompt="Design 10 fresh distinct benchmark cases (one per theme in order) testing this procedure. Each case tests the supplied structured record only. Write a short concrete English question asking for its decision, without revealing any answer. data is a JSON-encoded string of one object satisfying input_schema exactly. Use varied realistic fields, include tricky boundaries and clear positive and negative examples. Maximize coverage of applicable labels. Avoid ambiguity, repeated data, placeholders and compound violations. Label independently using the public procedure. Use unsupported only where no conclusion can be drawn. No private data. Do not copy examples.",
        response_schema=obj(
            **{str(i): obj(question=STR, data=STR, label=STR) for i in range(10)}
        ),
    )


def submit(jobs):
    lab = Path(os.environ["C"])
    sys.path.insert(0, str(lab))
    args = SimpleNamespace(
        out=Path(os.environ["R"]) / "raw", lab=lab, python=Path(os.environ["P"])
    )

    def run(job):
        tag, model, packet = job
        work = args.out / tag
        raw = encode(packet).encode()
        if work.exists():
            from hashlib import sha256

            assert (
                json.loads((work / "decision.json").read_text())["request_sha256"]
                == sha256(raw).hexdigest()
            )
            return
        infer(args, (tag, model, tag.split("-")[0], tag.split("-")[0], raw))

    with ThreadPoolExecutor(max_workers=2) as pool:
        for i in range(0, len(jobs), 2):
            list(pool.map(run, jobs[i : i + 2]))


def authors():
    return [
        (f"author-{j:02}", "gpt-6.3-astra", author(j, n)) for j, n in enumerate(NAMES)
    ]


if __name__ == "__main__":
    submit(authors())
