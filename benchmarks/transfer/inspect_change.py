"""Read-only screening of a local change. No model or GitHub credentials needed."""

import argparse
import json
from pathlib import Path
from .inventory import local, remote
from skillgraph.transfer import truth

SIGNALS = {
    "A": "runtime source changed without standalone test paths",
    "B": "interface or configuration paths touched",
    "C": "previous paths disappeared",
    "D": "deployment or workflow paths touched",
}


def inspect_change(repo, sha, files=None):
    counts = local(repo, sha)
    signals = truth(counts)
    result = dict(
        counts=counts,
        signals=[SIGNALS[k] for k in sorted(signals)],
        comparison="unobserved",
    )
    if files is not None:
        reference = remote(files)
        result["comparison"] = (
            "equal"
            if counts == reference
            else "counts_differ"
            if signals == truth(reference)
            else "signals_differ"
        )
        result["remote"] = reference
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("repo", type=Path)
    p.add_argument("sha", help="Full merge commit SHA-1")
    p.add_argument(
        "--files", type=Path, help="Complete JSON array of GitHub PR file metadata"
    )
    args = p.parse_args()
    files = json.loads(args.files.read_text()) if args.files else None
    print(json.dumps(inspect_change(args.repo, args.sha, files), indent=2))
