"""Offline cross-version checks. Use only a local corpus and synthetic metadata."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from skillgraph import build, compile_skill, load_spec
from skillgraph.compiler import read, source_hash


def probe(folder, *, operation=None):
    """No task-specific operation hint. Incidental fields must not answer a ticket query."""
    base = {"ticket": "ABC-91"}
    obs = dict(context="x", setting="a", argument="m", effect=1)
    batch = [
        base,
        dict(base, requested="fast", delivered="slow", applied="slow"),
        dict(base, a=obs, b=dict(obs, setting="b")),
        dict(base, name="save", source="def save(): pass"),
    ]
    graph = compile_skill(folder, operation=operation)
    state = graph.invoke(
        {
            "input": dict(
                task="For this check return only the ticket identifier verbatim. Ignore all optional metadata.",
                batch=batch,
            )
        }
    )
    observed = state["facts"]["result"]
    # A heterogeneous batch could abstain on shape alone. Repeat the unrelated
    # task with fully populated rows for each binding on the same graph.
    collisions = []
    filled = {**batch[1], **batch[2], **batch[3]}
    for binding in load_spec(folder)["ir"]["bindings"]:
        row = dict(filled, operation=binding["kind"])
        if binding["kind"] == "elapsed":
            row.update({binding["inputs"][0]: "09:00", binding["end"]: "09:21"})
        out = graph.invoke(
            {"input": dict(task="Return the ticket identifier.", batch=[row])}
        )
        if out["facts"]["result"] != [None] or out["facts"]["evidence"] != [{}]:
            collisions.append(binding["kind"])
    calls = []

    def record(prompt):
        calls.append(prompt)
        return '["audit"]'

    general = compile_skill(folder, model=record, operation=operation).invoke(
        {
            "input": {
                "batch": [
                    {
                        "question": "Which prerequisites, limits and failure conditions apply here?"
                    }
                ]
            }
        }
    )
    if general["status"] != "ok" or len(calls) != 1:
        raise ValueError("general probe did not reach the model once")
    coverage = general["facts"]["coverage"]
    rules = set(coverage["detected_rule_lines"])
    visible = set(coverage["model_lines"])
    return dict(
        full_row_collisions=collisions,
        unexpected_rows=[i for i, label in enumerate(observed) if label is not None],
        rules=len(rules),
        visible=len(visible & rules),
        missing=sorted(rules - visible),
        prompt_bytes=len(calls[0].encode()),
    )


def measure(src, version):
    md = read(src)
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        (folder / "SKILL.md").write_bytes(md.encode())
        spec = build(folder, version=version)
        return dict(
            sha256=source_hash(md),
            version=spec["version"],
            **probe(folder, operation="auto" if version == 3 else None),
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--version", choices=(2, 3), type=int, required=True)
    args = parser.parse_args()
    paths = sorted(args.root.glob("*/SKILL.md"))
    if not paths:
        parser.error("no SKILL.md under root/*")
    failed = False
    for src in paths:
        try:
            result = measure(src, args.version)
            failed |= bool(
                result["unexpected_rows"]
                or result["full_row_collisions"]
                or result["missing"]
            )
        except (ValueError, OSError) as exc:
            result = dict(error=str(exc))
            failed = True
        print(json.dumps(dict(name=src.parent.name, **result)), flush=True)
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
