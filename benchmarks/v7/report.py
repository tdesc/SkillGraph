"""Generate a compact side-by-side Markdown table and paired CSV."""

import csv
from collections import Counter
from skillgraph import bench_v7 as bench, study_v7
from .publish import HERE

ORDER = ["text", "cold", "v6_frozen", "v6_online", "v7_frozen", *bench.CELLS]
NAMES = {
    "text": "Sol text",
    "cold": "Graph without memory",
    "v6_online": "v6 online",
    "v6_frozen": "v6 frozen",
    "v7_frozen": "v7 frozen",
}


def label(arm):
    if arm in NAMES:
        return NAMES[arm]
    return (
        "v7 "
        + arm
        + " "
        + ("".join(c for c, x in zip("DFS", arm) if x == "1") or "off")
    )


def report():
    result, rows = study_v7.score(HERE)
    phases = result["phases"]
    columns = ["warm", "shift", "stable", "persist", "return", "post"]
    table = [
        "# 360 tickets across 12 installations",
        "",
        "Exact diagnoses on inspected records. Reads and first hits cover the 240 post-warmup tickets. The three switches represent drift response (D), discounting (F) and strategy selection (S).",
        "",
        "| Policy | Warm /120 | Shift /80 | Stable /80 | Persistent /40 | Return /40 | Post /240 | First /240 | Reads |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for a in ORDER:
        post = phases["post"]["arms"][a]
        values = (
            [label(a)]
            + [phases[c]["arms"][a]["hits"] for c in columns]
            + [post["first"], post["reads"]]
        )
        table.append("| " + " | ".join(map(str, values)) + " |")
    table.extend(
        [
            "",
            "## Alert and recovery windows",
            "",
            "Each shift and each return starts one ten-round window. Delay is the one-based index of the first alert. Recovery is the second of two consecutive first-probe hits. Medians use observed events only.",
            "",
            "| Policy | Detected /12 | Median delay | Warm alerts | Stable alerts | Recovered /12 | Median recovery |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for a in ORDER:
        t = result["timing"][a]
        values = [
            label(a),
            t["detection"]["count"],
            t["detection"]["median"] or "—",
            phases["warm"]["arms"][a]["alerts"],
            phases["stable"]["arms"][a]["alerts"],
            t["recovery"]["count"],
            t["recovery"]["median"] or "—",
        ]
        table.append("| " + " | ".join(map(str, values)) + " |")
    table.extend(
        [
            "",
            "## Matched contrasts",
            "",
            "v7 full compared with online v6. The last three columns are the mean change in correct counts when each switch is enabled, averaging over the four combinations of the other switches. These contrasts include subsequent changes to each policy's feedback.",
            "",
            "| Phase | Wins | Losses | Ties | Site sign flip p | D | F | S |",
            "|---|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for c in columns:
        p = phases[c]["full_vs_v6"]
        table.append(
            "| "
            + " | ".join(
                map(
                    str,
                    [c, p["wins"], p["losses"], p["ties"], round(p["p_site"], 4)]
                    + [phases[c]["effects"][i]["hits"] for i in "DFS"],
                )
            )
            + " |"
        )
    table.extend(
        [
            "",
            "The first shift comparison was specified as primary. All other contrasts are descriptive. [Protocol](PLAN.md) · [Raw paired rows](rows.jsonl) · [Study](README.md)",
        ]
    )
    (HERE / "comparison.md").write_text("\n".join(table) + "\n")
    with (HERE / "comparison.csv").open("w", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(
            [
                "id",
                "site",
                "round",
                "phase",
                "arm",
                "correct",
                "first_hit",
                "first_probe",
                "second_probe",
                "expert",
                "alarm",
                "filing",
            ]
        )
        for r in rows:
            writer.writerow(
                [
                    r["id"],
                    r["site"],
                    r["round"],
                    bench.group(r),
                    r["arm"],
                    int(r["correct"]),
                    int(r["first"]),
                    r["path"][0],
                    r["path"][1] if len(r["path"]) > 1 else "",
                    r.get("expert"),
                    r.get("alarm"),
                    r.get("status"),
                ]
            )
    print("Selected experts", Counter(r["expert"] for r in rows if r["arm"] == "111"))
    print(
        "Filing outcomes", Counter(r.get("status") for r in rows if r["arm"] != "text")
    )
    print("First shift", phases["shift"]["full_vs_v6"])


if __name__ == "__main__":
    report()
