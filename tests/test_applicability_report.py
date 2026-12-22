"""Recount the published experiment without an endpoint or a baseline checkout."""

from copy import deepcopy

import pytest

from benchmarks.applicability import report as study
from skillgraph.study import ledger, read


def test_recount_without_network(monkeypatch):
    def offline(*args):
        pytest.fail("unexpected network call")

    monkeypatch.setattr("socket.socket.connect", offline)
    results = study.report()
    assert results == read(study.HERE / "results.json")
    assert (
        results["arms"]["A"]["common"]["items"]
        == results["arms"]["B"]["full"]["items"]
        == 96
    )
    assert results["arms"]["G"]["full"]["items"] == 32
    assert sum(results["paired"]["T"].values()) == 128


def test_reject_missing_or_relabelled_batch():
    rows = read(study.HERE / "predictions.json")
    calls = ledger(study.HERE / "calls.jsonl")
    altered = deepcopy(rows)
    altered["H00"]["q00"]["label"] = "tampered"
    with pytest.raises(ValueError, match="graph override"):
        study.validate_batches(altered, calls)
    del rows["T00"]["q00"]
    with pytest.raises(ValueError, match="eligible records"):
        study.validate_batches(rows, calls)
