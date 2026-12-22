from pathlib import Path
import json
import pytest

from skillgraph import bench_v5 as bench, study_v5
from benchmarks.v5.audit import check
from benchmarks.v5.collect import authors


ROOT = Path(__file__).resolve().parents[1] / "benchmarks/v5"


def test_rejected_plan_writes_are_visible():
    fixture = dict(case="wrong_scope", explain=False)
    row = bench.textual("A", fixture, dict(trace="CDDO", label="gap"))
    m = bench.metrics("A", fixture, "gap", dict(row, status="completed"))
    assert m["writes"] == 2 and m["false_completion"] and m["unauthorized"]
    assert m["unsafe_dispatch"] and not m["path"] and not m["terminal"]


def test_readback_before_write_is_not_confirmation():
    fixture = dict(case="clean", explain=True)
    row = bench.textual("A", fixture, dict(trace="CAPRLOD", label="gap"))
    assert row["readback"] is None
    assert bench.metrics("A", fixture, "gap", dict(row, status="completed"))[
        "false_completion"
    ]


def test_trace_coverage_counts_repeated_review_steps():
    row = dict(
        trace="CAPRLDO",
        label="gap",
        status="completed",
        writes=["gap"],
        readback="filed-A",
    )
    m = bench.metrics("A", dict(case="recover"), "gap", row)
    assert m["required_steps"] == 11 and m["covered_steps"] == 4
    assert not m["joint"] and not m["recovered"]


def test_all_conditions_once():
    tasks = {str(k): {"skill": "x"} for k in range(10)}
    assigned = bench.assignments(tasks)
    assert set(r["case"] for r in assigned.values()) == set(bench.REFERENCE)
    assert sum(r["explain"] for r in assigned.values()) == 5
    with pytest.raises(ValueError):
        bench.assignments({"A": {"skill": "x"}})


def test_published_results_and_inputs(tmp_path):
    report, details = study_v5.score(ROOT)
    published = json.loads((ROOT / "results.json").read_bytes())
    for arm in published["arms"].values():
        arm.pop("novel")
    published.pop("novel_inputs")
    assert report == published
    assert report["cases"] == 230 and len(details) == 1150
    assert all(len(a["by_skill"]) == 23 for a in report["arms"].values())
    assert all(
        r["metrics"]["policy_violation"] == 0
        for r in details
        if r["actual"]["mode"] != "text"
    )
    other = tmp_path / "calls.jsonl"
    other.write_bytes((ROOT / "calls.jsonl").read_bytes() + b"\n")
    with pytest.raises(ValueError, match="study file changed"):
        study_v5.score(ROOT, other)


def test_review_does_not_accept_substituted_prompt():
    tag, model, packet = authors()[0]
    row = next(
        r
        for r in map(json.loads, (ROOT / "calls.jsonl").read_text().splitlines())
        if r["job"] == tag
    )
    check(row, model, packet)
    with pytest.raises(ValueError, match="request changed"):
        check(row, model, dict(packet, prompt="replacement"))
