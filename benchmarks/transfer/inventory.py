"""Private readers. Never publish paths or commit metadata."""

import json
import re
import subprocess
from pathlib import PurePosixPath
from skillgraph.study import require


def local(repo, sha):
    require(bool(re.fullmatch("[a-f0-9]{40}", sha)), "commit required")
    parts = (
        subprocess.check_output(
            ["git", "diff", "--name-status", "--no-renames", "-z", sha + "^1", sha],
            cwd=repo,
        )
        .decode()
        .rstrip("\0")
        .split("\0")
    )
    changes = dict(zip(parts[1::2], parts[::2], strict=True))
    require(bool(changes), "empty patch")
    source = tests = contracts = lost = delivery = 0
    for name, status in changes.items():
        p = PurePosixPath(name)
        test = (
            bool({"test", "tests"} & set(p.parts[:-1]))
            or p.name.startswith("test_")
            or p.name.endswith(("_test.py", "_test.rs", ".test.ts", ".test.js"))
        )
        tests += test
        source += (
            not test
            and name.startswith(("app/", "crates/", "scripts/"))
            and p.suffix in {".py", ".rs", ".sh", ".ts", ".js"}
        )
        contracts += (
            name.startswith(("configs/", "protos/"))
            or p.name in {"Cargo.toml", "pyproject.toml", "requirements.txt"}
            or p.name.endswith(".proto")
        )
        lost += status == "D"
        delivery += name.startswith(
            ("deploy/", "ops/", ".github/workflows/")
        ) or p.name.startswith(("Dockerfile", "docker-compose"))
    return dict(A=[source, tests], B=contracts, C=lost, D=delivery)


def remote(files):
    """Second extractor uses GitHub statuses and regex, with no local reader calls."""
    require(0 < len(files) < 3000, "missing or truncated remote inventory")
    present = {f["filename"] for f in files if f["status"] != "removed"}
    removed = {f["filename"] for f in files if f["status"] == "removed"}
    removed.update(f["previous_filename"] for f in files if f["status"] == "renamed")
    paths = present | removed

    def matching(pattern):
        return {p for p in paths if re.search(pattern, p)}

    test = matching(r"(^|/)tests?/|(^|/)test_[^/]*$|_test\.(py|rs)$|\.test\.(ts|js)$")
    runtime = matching(r"^(app|scripts|crates)/.*\.(py|rs|sh|js|ts)$") - test
    interface = matching(
        r"^(configs|protos)/|(^|/)(Cargo\.toml|pyproject\.toml|requirements\.txt)$|\.proto$"
    )
    deployment = matching(
        r"^(deploy|ops|\.github/workflows)/|(^|/)(Dockerfile|docker-compose)"
    )
    return dict(
        A=[len(runtime), len(test)],
        B=len(interface),
        C=len(removed - present),
        D=len(deployment),
    )


def read(repo, scratch):
    tasks = json.loads((scratch / "private.json").read_text())
    return [
        (
            t["title"],
            local(repo, t["sha"]),
            remote(json.loads((scratch / "files" / t["pr"]).read_text())),
        )
        for t in tasks
    ]
