"""Recompute the published comparison without network access."""

import json
from pathlib import Path

import pytest

from benchmarks import compare, report

ROOT = Path(__file__).resolve().parents[1] / "benchmarks"


def test_public_report():
    text, graph = ROOT / "text.jsonl", ROOT / "graph.jsonl"
    assert report.report(text, graph) == (ROOT / "RESULTS.md").read_text()
    html = compare.render(text, graph)
    assert html.count("<section ") == 20
    assert html.count("<article>") == 42


def test_changed_prompt_rejected(tmp_path):
    trial = json.loads((ROOT / "text.jsonl").read_text().splitlines()[0])
    trial["calls"][0]["prompt"] += " added"
    path = tmp_path / "trace.jsonl"
    path.write_text(json.dumps(trial))
    with pytest.raises(ValueError, match="prompt or model drift"):
        report.verify(path, "text")
