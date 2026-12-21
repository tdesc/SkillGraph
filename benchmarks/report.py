"""Reconstruct every prompt and decision before scoring saved completions."""

import argparse
import json
from pathlib import Path
from unittest.mock import patch
from statistics import median
import yaml
from . import run


def verify(path, arm):
    cases = {
        (s, c["id"]): c
        for s in run.LABELS
        for c in yaml.safe_load((run.SKILLS / s / "cases.yaml").read_text())
    }
    rows = {}
    for line in path.read_text().splitlines():
        row = json.loads(line)
        key = (row["skill"], row["id"])
        if key in rows or key not in cases or row["arm"] != arm:
            raise ValueError(f"{path}: unexpected or repeated trial {key}")
        recorded = iter(row["calls"])

        def replay(args, calls, prompt):
            c = next(recorded)
            if prompt != c["prompt"] or c["model"] != run.DEFAULT_MODEL:
                raise ValueError(f"{key}: prompt or model drift")
            calls.append(c)
            return c["raw"].strip().strip("`").strip().lower()

        with patch.object(run, "ask", replay):
            result = run.trial(None, key[0], cases[key], arm)
        if (
            next(recorded, None) is not None
            or any(result[k] != v for k, v in row.items() if k != "seconds")
            or set(row) != set(result)
        ):
            raise ValueError(f"{key}: replay differs")
        rows[key] = row
    if rows.keys() != cases.keys():
        raise ValueError(f"{path}: incomplete set")
    return rows


def metrics(group):
    calls = [c for r in group for c in r["calls"]]
    usage = [c["usage"] for c in calls]
    return [
        sum(r["trace_ok"] for r in group),
        sum(r["answer_ok"] for r in group),
        sum(r["answer_ok"] and r["trace_ok"] for r in group),
        len(calls),
        *[
            sum(u[t] for u in usage)
            if all(u and t in u for u in usage)
            else "unavailable"
            for t in ["prompt_tokens", "completion_tokens"]
        ],
        round(sum(r["seconds"] for r in group), 1),
        round(median(r["seconds"] for r in group), 1),
    ]


def report(text, graph):
    t, g = verify(text, "text"), verify(graph, "graph")
    pairs = list(zip(metrics(list(t.values())), metrics(list(g.values()))))
    lines = [
        "# Text vs graph · 20 paired cases",
        "",
        "Qwen2.5-7B-Instruct-4bit · greedy decoding · 5 fixtures per skill · 1 run per arm.",
        "See the [protocol](PROTOCOL.md), [text calls](text.jsonl) and [graph calls](graph.jsonl).",
        "The text arm ran first. The graph arm reused the case order. Each arm asked the model for its own final label.",
        "",
        "| Metric | Text | Graph |",
        "|---|---:|---:|",
    ]
    for k, (a, b) in zip(
        [
            "Exact trace / 20",
            "Correct label / 20",
            "Both / 20",
            "Model calls",
            "Prompt tokens",
            "Generated tokens",
            "Total seconds",
            "Median seconds per case",
        ],
        pairs,
    ):
        lines.append(f"| {k} | {a} | {b} |")
    lines.extend(
        [
            "",
            "## Per skill",
            "",
            "Counts out of five. Each pair reads **text → graph**.",
            "",
            "| Skill | Exact route | Correct label | Both |",
            "|---|---:|---:|---:|",
        ]
    )
    for s in run.LABELS:
        left, right = [
            metrics([r for k, r in rows.items() if k[0] == s]) for rows in [t, g]
        ]
        lines.append(
            f"| [{s}](../skillgraph/skills/{s}) | "
            + " | ".join(f"{a} → {b}" for a, b in zip(left[:3], right[:3]))
            + " |"
        )
    lines.extend(["", "## Paired decisions", ""])
    for name, key in [("route", "trace_ok"), ("label", "answer_ok")]:
        diffs = [int(g[k][key]) - int(t[k][key]) for k in g]
        lines.append(
            f"- Graph {name} wins {diffs.count(1)}, ties {diffs.count(0)}, losses {diffs.count(-1)}."
        )
    lines.extend(
        [
            "",
            "Routes show completed tools. A rejected request is visible in the raw calls. The last column compares model labels, even if execution stopped early.",
            "",
            "| Case | Text tools | Graph tools | Expected | Text → graph label |",
            "|---|---|---|---|---|",
        ]
    )

    def path(r):
        steps = " → ".join(h["op"] for h in r["history"]) or "—"
        return steps + (" (" + r["status"] + ")" if r["status"] != "ok" else "")

    for k in sorted(g):
        a, b = t[k], g[k]
        lines.append(
            f"| {k[0]} {k[1]} | {path(a)} | {path(b)} | {a['expected']} | {a['label']} → {b['label']} |"
        )
    lines.extend(
        [
            "",
            "## Reading the numbers",
            "",
            "The benchmark tests whether an LLM follows a written procedure and whether a graph enforces its encoded version. Both use the same operations. A graph can enforce the wrong policy just as consistently. Cases were written alongside the workflows. They are small, synthetic and visible to the authors. There is no held-out evaluation or estimate for other models.",
            "",
            "Timing sums measured trials, including graph compilation per graph case. Server load, caches and arm order were uncontrolled. The model endpoint supplied token counts. Authoring, draft generation and review are outside these costs. Offline replay verifies recorded prompts and outcomes, not provider authenticity or inference determinism.",
        ]
    )
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("text", type=Path)
    p.add_argument("graph", type=Path)
    a = p.parse_args()
    print(report(a.text, a.graph), end="")
