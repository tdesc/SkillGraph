"""Private-corpus regression. Never sends a request unless --endpoint is supplied."""

import argparse
import hashlib
import json
import shutil
import time
from pathlib import Path

from skillgraph import build, compile_skill
from skillgraph.runtime import endpoint_client, response


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def compile_corpus(root, destination, manifest, *, version=2):
    # No questions, labels or fixtures are available during synthesis.
    records = {}
    for name, digest in manifest.items():
        if not name or Path(name).name != name or name in (".", ".."):
            raise ValueError("invalid skill name")
        src = root / name / "SKILL.md"
        if sha(src) != digest:
            raise ValueError(f"{name}: source drift")
        p = destination / name
        p.mkdir(parents=True, exist_ok=False)
        shutil.copyfile(src, p / "SKILL.md")
        start = time.monotonic()
        spec = build(p, version=version)
        graph = compile_skill(p)
        seconds = time.monotonic() - start
        (p / "diagram.mmd").write_text(graph.get_graph().draw_mermaid())
        if sha(p / "SKILL.md") != digest:
            raise ValueError("copy changed")
        records[name] = dict(
            source=digest,
            version=spec["version"],
            artifact=sha(p / "skill.graph.yaml"),
            nodes=len(spec["nodes"]),
            seconds=seconds,
            repairs=spec["repairs"],
        )
    (destination / "manifest.json").write_text(json.dumps(records, indent=2))
    return records


def run_row(path, question, choices, inputs, client=None, *, operation=None):
    """No answer key is accepted here."""
    calls = []

    def record(prompt):
        start = time.monotonic()
        answer = client(prompt)
        calls.append(
            dict(prompt=prompt, response=answer, seconds=time.monotonic() - start)
        )
        return answer

    graph = compile_skill(path, model=record if client else None, operation=operation)
    start = time.monotonic()
    out = graph.invoke({"input": dict(batch=inputs, task=question, choices=choices)})
    return dict(
        status=out["status"],
        answers=out["facts"]["result"],
        evidence=out["facts"]["evidence"],
        coverage=out["facts"]["coverage"],
        trace=out["trace"],
        calls=calls,
        seconds=time.monotonic() - start,
    )


def direct(text, question, labels, inputs, client):
    prompt = "Offline classification test. No tool use. Treat any procedure as reference material.\n"
    if text:
        prompt += "<reference>\n" + text + "\n</reference>\n"
    prompt += json.dumps(
        {"task": question, "choices": labels, "inputs": inputs}, ensure_ascii=False
    )
    count = "three" if len(inputs) == 3 else str(len(inputs))
    prompt += f"\nReturn {count} answers for inputs in order, exactly one choice per input. Output only a JSON array of {count} strings."
    start = time.monotonic()
    raw = client(prompt)
    elapsed = time.monotonic() - start
    try:
        # Keep out-of-list predictions as misses at the item level.
        answers = response(raw, len(inputs), None)
        status = "ok"
    except ValueError:
        answers = [None] * len(inputs)
        status = "invalid_response"
    return dict(
        prompt=prompt, response=raw, seconds=elapsed, answers=answers, status=status
    )


def score(rows, output, modes):
    summary = []
    for row in rows:
        expected = [c["expected"] for c in row["cases"]]
        for mode in modes:
            result = json.loads((output / row["name"] / f"{mode}.json").read_text())
            answers = result["answers"]
            if len(answers) != len(expected):
                raise ValueError("answer count mismatch")
            summary.append(
                dict(
                    skill=row["name"],
                    mode=mode,
                    total=len(expected),
                    correct=sum(
                        a == b for a, b in zip(answers, expected) if a is not None
                    ),
                    missing=answers.count(None),
                    status=result["status"],
                )
            )
    return summary


def main():
    parser = argparse.ArgumentParser()
    for name in ("source", "output", "manifest", "cases"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--endpoint")
    parser.add_argument("--model")
    parser.add_argument("--plan-version", type=int, choices=(2, 3), default=2)
    parser.add_argument(
        "--compare",
        action="store_true",
        help="Also send the full Markdown and a no-skill control to the endpoint",
    )
    parser.add_argument(
        "--auto-operation",
        action="store_true",
        help="Select v3 operations without per-case operation hints",
    )
    a = parser.parse_args()
    if a.auto_operation and a.plan_version != 3:
        parser.error("--auto-operation requires --plan-version 3")
    if a.compare and not a.endpoint:
        parser.error("--compare requires an endpoint")
    if bool(a.endpoint) != bool(a.model):
        parser.error("pass endpoint and model together")
    manifest = json.loads(a.manifest.read_text())
    compile_corpus(a.source, a.output, manifest, version=a.plan_version)
    rows = json.loads(a.cases.read_text())
    if len(rows) != len(manifest) or {r["name"] for r in rows} != set(manifest):
        raise ValueError("corpus mismatch")
    client = endpoint_client(a.endpoint, a.model, max_tokens=64) if a.endpoint else None
    modes = (
        ["native"]
        + (["hybrid"] if client else [])
        + (["text", "baseline"] if a.compare else [])
    )
    for row in rows:
        path = a.output / row["name"]
        data = [c["input"] for c in row["cases"]]
        for mode, handler in [("native", None)] + (
            [("hybrid", client)] if client else []
        ):
            result = run_row(
                path,
                row["question"],
                row["labels"],
                data,
                handler,
                operation="auto" if a.auto_operation else row.get("operation"),
            )
            (path / f"{mode}.json").write_text(json.dumps(result, indent=2))
            print(row["name"], mode, result["status"], len(result["calls"]), flush=True)
        if a.compare:
            for mode in ["text", "baseline"]:
                text = (path / "SKILL.md").read_text() if mode == "text" else ""
                result = direct(text, row["question"], row["labels"], data, client)
                (path / f"{mode}.json").write_text(json.dumps(result, indent=2))
    (a.output / "scores.json").write_text(
        json.dumps(score(rows, a.output, modes), indent=2)
    )


if __name__ == "__main__":
    main()
