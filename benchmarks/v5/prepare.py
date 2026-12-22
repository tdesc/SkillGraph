"""Blind second read. Keep author answers out of the public task stream."""

import json
import os
import random
from pathlib import Path
from .collect import NAMES, SYSTEM, STR, context, obj, submit


def cases(raw):
    tasks = {}
    key = {}
    for j, n in enumerate(NAMES):
        a = json.loads(raw[f"author-{j:02}"]["raw_text"])
        for i in range(10):
            t = a[str(i)]
            k = f"S{j:02}{i}"
            tasks[k] = dict(skill=n, question=t["question"], data=json.loads(t["data"]))
            key[k] = t["label"]
    return tasks, key


def groups(tasks):
    ids = sorted(tasks)
    random.Random(529011).shuffle(ids)
    return [ids[i : i + 23] for i in range(0, len(ids), 23)]


def packet(tasks, group):
    return dict(
        instructions={
            n: context(n) for n in sorted({tasks[k]["skill"] for k in group})
        },
        items={k: tasks[k] for k in group},
    )


def judges(tasks):
    return [
        (
            f"blind-{j:02}",
            "gpt-6.1-terra",
            dict(
                request_id=f"blind-{j}",
                system=SYSTEM,
                prompt="Independently classify each structured observation. Use the specified skill, procedure and notation. Return exactly one decision label from the options of each skill. No tools and no other text.",
                **packet(tasks, g),
                response_schema=obj(**{k: STR for k in g}),
            ),
        )
        for j, g in enumerate(groups(tasks))
    ]


def ledger():
    return {
        p.parent.name: json.loads(p.read_bytes())
        for p in (Path(os.environ["R"]) / "raw").glob("*/decision.json")
    }


if __name__ == "__main__":
    tasks, _ = cases(ledger())
    submit(judges(tasks))
