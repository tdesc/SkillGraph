from copy import deepcopy
import json
import sys
import pytest
from benchmarks.v9 import audit, trial
from skillgraph import skillbench, study_v9 as study
from skillgraph.study import read


def test_schedule_separates_linkage_groups_and_arms():
    jobs = trial.schedule()
    assert len({k for k, _, _ in jobs}) == 32
    for arm in study.ARMS:
        blocks = [b for k, a, b in jobs if a == arm]
        assert sorted(i for b in blocks for i in b) == list(range(48))
        assert all(len(set(i // 4 for i in b)) == 6 for b in blocks)


def test_no_reference_or_counts_in_semantic_packet():
    tasks = [
        dict(
            title=str(i), paths=["test"], remote={"private": True}, local={"A": [1, 1]}
        )
        for i in range(48)
    ]
    items = trial.corpus(tasks)
    batch = {c["id"]: c["semantic"] for c in items[:1]}
    p = trial.packet("case", batch, False)
    assert "rules" not in p and "private" not in json.dumps(p)
    assert set(next(iter(p["items"].values()))) == {"titles", "paths"}


def test_published_replay(capsys, monkeypatch, tmp_path):
    audit.audit()
    capsys.readouterr()
    dst = tmp_path / "rows"
    monkeypatch.setattr(
        sys,
        "argv",
        ["skillbench", "v9", str(trial.HERE), "--replay", "--details", str(dst)],
    )
    skillbench.main()
    s = json.loads(capsys.readouterr().out)
    assert len(dst.read_text().splitlines()) == s["n"] == 48
    assert s["distinct"] == 44 and s["total"]["calls"] == 112
    for k, row in s["arms"].items():
        assert row["usage"]["calls"] == (8 if k.startswith("v9") else 48)


def test_bad_public_ledger():
    data = read(trial.HERE / "study.json")
    for action in ("duplicate", "private", "local", "unknown_cost"):
        bad = deepcopy(data)
        if action == "duplicate":
            bad["usage"][-1] = bad["usage"][0]
        if action == "private":
            bad["cases"][0]["title"] = "private"
        if action == "local":
            a = bad["cases"][0]["answers"]["v9-high"]
            a["flags"] = "A" if not a["flags"] else ""
        if action == "unknown_cost":
            bad["usage"][0]["usage"]["input_tokens"] = None
        with pytest.raises(ValueError):
            study.check(bad)
