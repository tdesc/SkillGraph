"""Offline cross-version checks. Use only a local corpus and synthetic metadata."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from skillgraph import build, compile_skill
from skillgraph.compiler import read, source_hash


def probe(folder):
    """No authorized operation. Incidental fields must not answer a ticket query."""
    base = {"ticket": "ABC-91"}
    obs = dict(context="x", setting="a", argument="m", effect=1)
    batch = [
        base,
        dict(base, requested="fast", delivered="slow", applied="slow"),
        dict(base, a=obs, b=dict(obs, setting="b")),
        dict(base, name="save", source="def save(): pass"),
    ]
    state = compile_skill(folder).invoke(
        {
            "input": dict(
                task="For this check return only the ticket identifier verbatim. Ignore all optional metadata.",
                batch=batch,
            )
        }
    )
    observed = state["facts"]["result"]
    calls = []

    def record(prompt):
        calls.append(prompt)
        return '["audit"]'

    general = compile_skill(folder, model=record).invoke(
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
        return dict(sha256=source_hash(md), version=spec["version"], **probe(folder))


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
            failed |= bool(result["unexpected_rows"] or result["missing"])
        except (ValueError, OSError) as exc:
            result = dict(error=str(exc))
            failed = True
        print(json.dumps(dict(name=src.parent.name, **result)), flush=True)
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
