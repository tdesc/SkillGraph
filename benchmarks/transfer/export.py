"""Write a paired, title-free CSV and two human-readable tables."""

import csv
import json
from .trial import HERE
from skillgraph import transfer as t
from skillgraph.transfer_analysis import score
from skillgraph.study import read


def report():
    result, rows = score(HERE)
    cases = read(HERE / "study.json")["cases"]
    payload = json.dumps(
        dict(
            cases=cases,
            rows=rows,
            summary=result,
            keys=["".join(sorted(t.truth(c["remote"]))) for c in cases],
        ),
        ensure_ascii=False,
        separators=(",", ":"),
    ).replace("<", "\\u003c")
    html = (HERE / "viewer.template").read_text().replace("/*DATA*/", payload)
    (HERE / "reader.html").write_text(html)
    with (HERE / "comparison.csv").open("w", newline="", encoding="utf-8") as file:
        w = csv.writer(file, lineterminator="\n")
        w.writerow(
            [
                "episode",
                "phase",
                "reference",
                "rank",
                *[a + "_" + k for a in t.ARMS for k in ("path", "answer", "witness")],
            ]
        )
        for i, (c, r) in enumerate(zip(cases, rows, strict=True)):
            w.writerow(
                [
                    c["id"],
                    "warm" if i < 24 else "holdout",
                    "".join(sorted(t.truth(c["remote"]))),
                    c["rank"],
                    *[r[a][k] for a in t.ARMS for k in ("path", "answer", "witness")],
                ]
            )
    for lang in ("en", "ru"):
        title, labels, units = (
            (
                "Side by side",
                ["Text", "v7", "v8 fixed", "v8 online"],
                [
                    "Found",
                    "First",
                    "False",
                    "Abstained",
                    "Reads",
                    "Witnesses",
                    "Tokens¹",
                ],
            )
            if lang == "en"
            else (
                "Сравнение",
                ["Текст", "v7", "v8 по плану", "v8 online"],
                [
                    "Нашли",
                    "Сразу",
                    "Ошибки",
                    "Воздержались",
                    "Чтения",
                    "Свидетели",
                    "Токены¹",
                ],
            )
        )
        lines = ["# " + title, ""]
        for phase in ("holdout", "all"):
            group = result[phase]
            n = group["positive"]
            lines += [
                "## "
                + str(group["n"])
                + (" changes" if lang == "en" else " изменений"),
                "",
                "| "
                + ("Mode" if lang == "en" else "Режим")
                + " | "
                + " | ".join(units)
                + " |",
                "|---|" + "---:|" * 7,
            ]
            for arm, label in zip(t.ARMS, labels, strict=True):
                x = group["counts"][arm]
                numbers = [
                    f"{x['found']}/{n}",
                    x["first"],
                    x["false"],
                    x["abstain"],
                    x["reads"],
                    x["witnesses"],
                    result["token_cost"][arm] if phase == "all" else "—",
                ]
                lines.append(
                    "| " + label + " | " + " | ".join(map(str, numbers)) + " |"
                )
            lines.append("")
        lines += [
            "¹ Tokens are shown for the whole stream. Shared planning is counted once per mode. Never sum the rows."
            if lang == "en"
            else "¹ Токены показаны для полного потока. Первичное ранжирование общее и входит в каждую строку. Складывать строки нельзя."
        ]
        (HERE / ("comparison.md" if lang == "en" else "comparison.ru.md")).write_text(
            "\n".join(lines) + "\n"
        )


if __name__ == "__main__":
    report()
