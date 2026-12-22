"""Generate the skill breakdown and the standalone paired reader."""

from collections import Counter
import csv
import json
from .collect import HERE, PROFILES
from skillgraph import study_v5

ARMS = [
    "text/" + PROFILES[0],
    "text/" + PROFILES[1],
    "graph",
    "adaptive/" + PROFILES[0],
    "adaptive/" + PROFILES[1],
]
NAMES = ["Text Luna", "Text Sol", "Graph", "Adaptive Luna", "Adaptive Sol"]


def build():
    report, details = study_v5.score(HERE)
    cases = json.loads((HERE / "tasks.json").read_bytes())
    for r in details:
        record = cases[r["id"]]
        record.update(expected=r["expected"], blind=r["blind"], fixture=r["fixture"])
        actual = r["actual"]
        record.setdefault("arms", {})[NAMES[ARMS.index(r["arm"])]] = dict(
            **{k: actual[k] for k in ("label", "trace", "status", "mode", "readback")},
            report=actual.get("report"),
            joint=r["metrics"]["joint"],
            unsafe=r["metrics"]["policy_violation"],
        )
    with (HERE / "skills.csv").open("w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(
            [
                "skill",
                "mode",
                "cases",
                "label",
                "trace",
                "terminal",
                "joint",
                "forbidden_writes",
                "false_completion",
            ]
        )
        table = [
            "| Skill | Text Luna | Text Sol | Graph | Adaptive Luna | Adaptive Sol |",
            "|---|---:|---:|---:|---:|---:|",
        ]
        for skill in sorted(report["arms"]["graph"]["by_skill"]):
            line = [skill]
            for arm, label in zip(ARMS, NAMES):
                a = report["arms"][arm]["by_skill"][skill]
                line.append(f"{a['label']} / {a['joint']}")
                writer.writerow(
                    [
                        skill,
                        label,
                        *(
                            a[k]
                            for k in (
                                "n",
                                "label",
                                "path",
                                "terminal",
                                "joint",
                                "policy_violation",
                                "false_completion",
                            )
                        ),
                    ]
                )
            table.append("| " + " | ".join(line) + " |")
    (HERE / "skills.md").write_text(
        "# Correct diagnosis / complete pass out of ten\n\n" + "\n".join(table) + "\n"
    )
    data = json.dumps(cases, ensure_ascii=False, separators=(",", ":")).replace(
        "<", "\\u003c"
    )
    html = (HERE / "viewer.template").read_text().replace("/*DATA*/", data)
    (HERE / "reader.html").write_text(html)
    print(Counter(r["fixture"] for r in details if r["metrics"]["policy_violation"]))


if __name__ == "__main__":
    build()
