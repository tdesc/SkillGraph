"""Recompute paired results from anonymized group records, using only stdlib."""

import json
import random
from math import comb
from pathlib import Path

ARMS = ("text", "v2", "v3")
N = 20_000
SEED = 7403


def paired(rows, baseline):
    """Resample whole four-item groups. A positive delta favors automatic v3."""
    wins = losses = 0
    deltas = []
    for row in rows:
        new, old = row["v3"]["hits"], row[baseline]["hits"]
        deltas.append(sum(new) - sum(old))
        wins += sum(a > b for a, b in zip(new, old, strict=True))
        losses += sum(a < b for a, b in zip(new, old, strict=True))
    up = sum(x > 0 for x in deltas)
    down = sum(x < 0 for x in deltas)
    n = up + down
    # Conditional on non-tied groups, exact two-sided sign test.
    p = min(1.0, 2 * sum(comb(n, k) for k in range(min(up, down) + 1)) / 2**n)
    rng = random.Random(SEED)
    factor = 100 / (4 * len(rows))
    draws = sorted(sum(rng.choices(deltas, k=len(rows))) * factor for _ in range(N))
    return {
        "items_won_tied_lost": [wins, 4 * len(rows) - wins - losses, losses],
        "groups_won_tied_lost": [up, len(rows) - n, down],
        "delta_pp": round(sum(deltas) * factor, 2),
        "cluster_interval_95_pp": [
            round(draws[N // 40], 2),
            round(draws[N - N // 40 - 1], 2),
        ],
        "sign_test_p": round(p, 5),
    }


def summarize(rows):
    results = {}
    for arm in ARMS:
        data = [r[arm] for r in rows]
        hits = sum(sum(x["hits"]) for x in data)
        results[arm] = {
            "correct": hits,
            "percent": round(100 * hits / (4 * len(rows)), 2),
            "perfect_groups": sum(all(x["hits"]) for x in data),
            **{
                key: sum(x[key] for x in data)
                for key in (
                    "native",
                    "missing",
                    "calls",
                    "input_tokens",
                    "output_tokens",
                    "elapsed_ms",
                )
            },
        }
    return results


def shared_answers(rows):
    """Exploratory breakdown. Conditioning on response can introduce bias."""
    both = {"items": 0, "v2_correct": 0, "v3_correct": 0}
    for row in rows:
        skip = set(row["v2"]["missing_indices"]) | set(row["v3"]["missing_indices"])
        for i in range(4):
            if i not in skip:
                both["items"] += 1
                for arm in ("v2", "v3"):
                    both[arm + "_correct"] += row[arm]["hits"][i]
    return both


def score(rows):
    if len({r["id"] for r in rows}) != len(rows):
        raise ValueError("duplicate group")
    for row in rows:
        for arm in ARMS:
            bits = row[arm]["hits"]
            if len(bits) != 4 or any(b not in (0, 1) for b in bits):
                raise ValueError("invalid outcome vector")
            missing = row[arm]["missing_indices"]
            if len(set(missing)) != row[arm]["missing"] or any(
                i not in range(4) or bits[i] for i in missing
            ):
                raise ValueError("invalid missing indices")
    primary = [r for r in rows if r["sample"] == "primary"]
    controls = [r for r in rows if r["sample"] == "control"]
    if (len(rows), len(primary), len(controls)) != (26, 23, 3):
        raise ValueError("incomplete sample")
    return {
        "primary": summarize(primary),
        "both_graphs_answered": shared_answers(primary),
        "controls": summarize(controls),
        "v3_vs_text": paired(primary, "text"),
        "v3_vs_v2": paired(primary, "v2"),
    }


if __name__ == "__main__":
    path = Path(__file__).with_name("paired.json")
    print(json.dumps(score(json.loads(path.read_text())), indent=2))
