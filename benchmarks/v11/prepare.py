"""Private acquisition. No source code or diff bodies."""

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
from benchmarks.transfer import prepare, inventory
from skillgraph.study import require


def build(repo, base, prior, repository, folder):
    omit = {t["pr"] for t in prior}
    titles = {t["title"] for t in prior}
    tasks = []
    recent = prepare.select(repo, base)
    older = prepare.select(
        repo,
        subprocess.check_output(
            ["git", "rev-parse", recent[0]["sha"] + "^1"], cwd=repo, text=True
        ).strip(),
    )
    earliest = prepare.select(
        repo,
        subprocess.check_output(
            ["git", "rev-parse", older[0]["sha"] + "^1"], cwd=repo, text=True
        ).strip(),
    )
    archive = prepare.select(
        repo,
        subprocess.check_output(
            ["git", "rev-parse", earliest[0]["sha"] + "^1"], cwd=repo, text=True
        ).strip(),
    )
    for t in reversed(archive + earliest + older + recent):
        if t["pr"] in omit or t["title"] in titles:
            continue
        sha = t["sha"]
        files = (
            subprocess.check_output(
                ["git", "diff", "--name-only", "--no-renames", "-z", sha + "^1", sha],
                cwd=repo,
            )
            .decode()
            .split("\0")
        )
        names = sorted(p for p in files if p)
        if not names:
            continue
        titles.add(t["title"])
        tasks.append(
            dict(
                t,
                paths=["/".join(p.split("/")[-2:]) for p in names[:6]],
                local=inventory.local(repo, sha),
            )
        )
        if len(tasks) == 96:
            break
    require(len(tasks) == 96 and len(omit) == 264, "cohort")

    def acquire(t):
        files = prepare.fetch(repository, t["pr"])
        (folder / t["pr"]).write_text(json.dumps(files))
        t["remote"] = inventory.remote(files)

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(acquire, tasks))
    return tasks[::-1]


if __name__ == "__main__":
    import os
    from skillgraph.study import read

    p = Path(os.environ["R"])
    data = build(
        Path(os.environ["C"]),
        os.environ["BASE"],
        read(Path(os.environ["PRIOR"]))
        + read(Path(os.environ["PREVIOUS"]))
        + read(p.parent / "v10-1223/cases.json"),
        "tdesc/atma-clean",
        p,
    )
    (p / "cases.json").write_text(json.dumps(data, ensure_ascii=False))
