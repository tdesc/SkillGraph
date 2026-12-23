"""Private host preparation. Reads metadata only. Never commit the output directory."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import subprocess
from . import inventory
from .trial import ROOT
from skillgraph.study import require


def select(repo, base):
    require(bool(re.fullmatch("[a-f0-9]{40}", base)), "pin a commit")
    log = subprocess.check_output(
        [
            "git",
            "log",
            base,
            "--first-parent",
            "--merges",
            "--format=%H%x00%s%x00%b%x1e",
            "-200",
        ],
        cwd=repo,
    ).decode()
    tasks = []
    for line in log.split("\x1e"):
        if not line.strip():
            continue
        sha, subject, title = line.strip("\n").split("\x00", 2)
        m = re.match(r"Merge pull request #(\d+) ", subject)
        if not m or not title.strip():
            continue
        tasks.append(dict(sha=sha, pr=m[1], title=title.strip().splitlines()[0]))
        if len(tasks) == 120:
            break
    require(len({t["pr"] for t in tasks}) == 120, "need 120 different merged PRs")
    return tasks[::-1]


def fetch(repository, number):
    require(
        bool(re.fullmatch(r"[a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+", repository))
        and number.isdecimal(),
        "repository or PR",
    )
    output = subprocess.check_output(
        [
            "gh",
            "api",
            "--paginate",
            f"repos/{repository}/pulls/{number}/files?per_page=100",
            "--jq",
            ".[]|{filename,status,previous_filename}",
        ]
    )
    rows = [json.loads(line) for line in output.splitlines()]
    require(0 < len(rows) < 3000, "missing or truncated remote inventory")
    return rows


def prepare(repo, base, repository, folder):
    require(
        not folder.resolve().is_relative_to(ROOT)
        and not folder.resolve().is_relative_to(repo.resolve()),
        "use private external storage",
    )
    tasks = select(repo, base)
    folder.mkdir(mode=0o700, parents=True, exist_ok=False)
    (folder / "raw").mkdir()
    (folder / "files").mkdir()
    (folder / "private.json").write_text(json.dumps(tasks, ensure_ascii=False))

    def save(t):
        (folder / "files" / t["pr"]).write_text(json.dumps(fetch(repository, t["pr"])))

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(save, tasks))
    (folder / "input.json").write_text(
        json.dumps(inventory.read(repo, folder), ensure_ascii=False)
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("repo", type=Path)
    p.add_argument("base")
    p.add_argument("repository")
    p.add_argument("folder", type=Path)
    a = p.parse_args()
    prepare(a.repo, a.base, a.repository, a.folder)
