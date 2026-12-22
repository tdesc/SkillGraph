"""Secondary checks after collection. No model calls or replacement of trial results."""

from collections import Counter
import json

from . import run
from .score import dataset, required


def schema_routes(trial, tasks):
    """Match field names alone, before consulting any answer labels."""
    fields = {
        n: set(run.core.describe("core/" + n)["schema"]["properties"])
        for n in run.NAMES
    }
    result = {}
    for task in tasks:
        matches = [n for n, keys in fields.items() if keys == set(task["data"])]
        if len(matches) == 1:
            result[task["id"]] = (matches[0], trial.observe(matches[0], task["data"]))
        else:
            result[task["id"]] = (None, None)
    return result


def diagnostic():
    trial = run.Trial()
    matches = schema_routes(trial, run.read_tasks())
    tasks, key = dataset()
    issues = []
    both = Counter()
    for task in tasks:
        i = task["id"]
        k = key[i]
        route, obs = matches[i]
        expected = k["answer"]
        supported = expected != "unsupported"
        required(obs is None or obs["status"] == "ok", "schema dispatch failure")
        label = obs["facts"]["result"] if obs else None
        both["unique_input_shape"] += int(bool(route))
        both["shape_hits"] += int(label == expected)
        both["shape_unsupported_hits"] += int(not supported and label == expected)
        if supported:
            check = trial.observe(k["skill"], task["data"])
            required(check["status"] == "ok", "reference check error")
            if expected != check["facts"]["result"]:
                issues.append(
                    dict(
                        id=i,
                        skill=k["skill"],
                        author=expected,
                        graph=check["facts"]["result"],
                    )
                )
            else:
                both["reference_route_hits"] += 1
    return dict(**both, disagreements=issues)


if __name__ == "__main__":
    print(json.dumps(diagnostic(), indent=2))
