"""Small analytic checks for the reported paired experiment."""

import json
from pathlib import Path

import pytest

from benchmarks.holdout.score import paired, score


def pair(new, old):
    return {"v3": {"hits": new}, "v2": {"hits": old}}


def test_group_signs_and_item_counts_are_distinct():
    rows = [
        pair([1, 0, 0, 0], [0, 1, 0, 0]),
        pair([1, 1, 1, 1], [1, 0, 0, 0]),
        pair([0, 0, 0, 1], [0, 0, 0, 0]),
    ]
    report = paired(rows, "v2")
    assert report["items_won_tied_lost"] == [5, 6, 1]
    assert report["groups_won_tied_lost"] == [2, 1, 0]
    assert report["sign_test_p"] == 0.5
    assert report["delta_pp"] == 33.33
    assert report["cluster_interval_95_pp"] == [0, 75]


def test_constant_pair_is_a_tie():
    bits = [1, 0, 1, 0]
    stats = paired([pair(bits, bits)], "v2")
    assert stats["cluster_interval_95_pp"] == [0, 0]
    assert stats["sign_test_p"] == 1


def test_controls_cannot_shift_primary_totals():
    path = Path(__file__).resolve().parents[1] / "benchmarks/holdout/paired.json"
    rows = json.loads(path.read_text())
    baseline = score(rows)
    for row in rows:
        if row["sample"] == "control":
            row["v3"]["hits"] = [1 - hit for hit in row["v3"]["hits"]]
    result = score(rows)
    assert baseline["primary"] == result["primary"]
    assert baseline["v3_vs_v2"] == result["v3_vs_v2"]
    with pytest.raises(ValueError, match="duplicate"):
        score(rows + rows[:1])
    with pytest.raises(ValueError, match="incomplete"):
        score(rows[:-1])
